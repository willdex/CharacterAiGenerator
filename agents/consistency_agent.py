import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from validators import PaletteValidator, SilhouetteValidator


class ConsistencyAgent:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.palette_validator = PaletteValidator(self.config.get('palette', {}))
        self.silhouette_validator = SilhouetteValidator(self.config.get('silhouette', {}))
        self.consistency_threshold = self.config.get('consistency_threshold', 0.85)

    def check_color_consistency(self, frame_paths: List[str]) -> Tuple[bool, Dict]:
        valid, errors, palette_data = self.palette_validator.validate_animation_palette(frame_paths)

        results = {
            'valid': valid,
            'errors': errors,
            'data': palette_data
        }

        return valid, results

    def check_proportion_consistency(self, frame_paths: List[str]) -> Tuple[bool, Dict]:
        if len(frame_paths) < 2:
            return True, {'message': 'Need at least 2 frames for proportion check'}

        silhouettes = []
        proportions = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path)
                arr = np.array(img)

                if arr.shape[2] >= 4:
                    alpha = arr[:, :, 3]
                    silhouette = alpha > 127
                else:
                    silhouette = np.all(arr[:, :, :3] > 0, axis=2)

                silhouettes.append(silhouette)

                rows = np.any(silhouette, axis=1)
                cols = np.any(silhouette, axis=0)

                if np.any(rows) and np.any(cols):
                    height = np.where(rows)[0].max() - np.where(rows)[0].min() + 1
                    width = np.where(cols)[0].max() - np.where(cols)[0].min() + 1
                    proportions.append({'width': width, 'height': height, 'ratio': width/height if height > 0 else 0})

        if not proportions:
            return False, {'error': 'No valid silhouettes found'}

        avg_width = sum(p['width'] for p in proportions) / len(proportions)
        avg_height = sum(p['height'] for p in proportions) / len(proportions)
        avg_ratio = sum(p['ratio'] for p in proportions) / len(proportions)

        width_variance = sum((p['width'] - avg_width) ** 2 for p in proportions) / len(proportions)
        height_variance = sum((p['height'] - avg_height) ** 2 for p in proportions) / len(proportions)
        ratio_variance = sum((p['ratio'] - avg_ratio) ** 2 for p in proportions) / len(proportions)

        width_deviation = np.sqrt(width_variance)
        height_deviation = np.sqrt(height_variance)
        ratio_deviation = np.sqrt(ratio_variance)

        errors = []
        if width_deviation > avg_width * 0.1:
            errors.append(f"Width inconsistency: {width_deviation:.1f}px deviation")
        if height_deviation > avg_height * 0.1:
            errors.append(f"Height inconsistency: {height_deviation:.1f}px deviation")
        if ratio_deviation > 0.1:
            errors.append(f"Aspect ratio inconsistency: {ratio_deviation:.2f} deviation")

        results = {
            'valid': len(errors) == 0,
            'errors': errors,
            'data': {
                'avg_width': avg_width,
                'avg_height': avg_height,
                'avg_ratio': avg_ratio,
                'width_deviation': width_deviation,
                'height_deviation': height_deviation,
                'ratio_deviation': ratio_deviation,
                'proportions': proportions
            }
        }

        return len(errors) == 0, results

    def check_outline_consistency(self, frame_paths: List[str]) -> Tuple[bool, Dict]:
        if len(frame_paths) < 2:
            return True, {'message': 'Need at least 2 frames for outline check'}

        outline_data = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path)
                outline_info = self.extract_outline_properties(img)
                outline_data.append(outline_info)

        if not outline_data:
            return False, {'error': 'No valid frames loaded'}

        avg_thickness = sum(d['thickness'] for d in outline_data) / len(outline_data)
        avg_opacity = sum(d['opacity'] for d in outline_data) / len(outline_data)

        thickness_variance = sum((d['thickness'] - avg_thickness) ** 2 for d in outline_data) / len(outline_data)
        opacity_variance = sum((d['opacity'] - avg_opacity) ** 2 for d in outline_data) / len(outline_data)

        errors = []
        if thickness_variance > 0.5:
            errors.append(f"Outline thickness variance: {np.sqrt(thickness_variance):.2f}px")
        if opacity_variance > 0.1:
            errors.append(f"Outline opacity variance: {np.sqrt(opacity_variance):.2f}")

        consistent_colors = sum(1 for d in outline_data if self.colors_match(d['color'], outline_data[0]['color'])) / len(outline_data)
        if consistent_colors < 0.8:
            errors.append(f"Outline color inconsistency: {consistent_colors:.0%} match")

        results = {
            'valid': len(errors) == 0,
            'errors': errors,
            'data': {
                'avg_thickness': avg_thickness,
                'avg_opacity': avg_opacity,
                'thickness_variance': np.sqrt(thickness_variance),
                'opacity_variance': np.sqrt(opacity_variance),
                'color_consistency': consistent_colors,
                'outlines': outline_data
            }
        }

        return len(errors) == 0, results

    def extract_outline_properties(self, img: Image.Image) -> Dict:
        arr = np.array(img.convert('RGBA'))

        alpha = arr[:, :, 3]
        binary = alpha > 127

        edges = self.detect_edges(binary)

        outline_pixels = edges > 0
        outline_count = np.sum(outline_pixels)

        if outline_count == 0:
            return {'thickness': 0, 'opacity': 1.0, 'color': (0, 0, 0)}

        outline_coords = np.where(outline_pixels)
        center_y = np.mean(outline_coords[0])
        center_x = np.mean(outline_coords[1])

        color_sample_y = int(min(center_y, arr.shape[0] - 1))
        color_sample_x = int(min(center_x, arr.shape[1] - 1))

        outline_color = tuple(arr[color_sample_y, color_sample_x, :3])

        outline_alpha = arr[outline_coords[0], outline_coords[1], 3]
        avg_opacity = np.mean(outline_alpha) / 255.0

        return {
            'thickness': float(outline_count / (2 * (arr.shape[0] + arr.shape[1]))),
            'opacity': avg_opacity,
            'color': outline_color
        }

    def detect_edges(self, binary_img: np.ndarray) -> np.ndarray:
        padded = np.pad(binary_img, 1, mode='constant', constant_values=False)

        up = padded[:-2, 1:-1]
        down = padded[2:, 1:-1]
        left = padded[1:-1, :-2]
        right = padded[1:-1, 2:]

        edges = (binary_img != up) | (binary_img != down) | (binary_img != left) | (binary_img != right)

        return edges.astype(np.uint8)

    def colors_match(self, color1: Tuple[int, int, int], color2: Tuple[int, int, int], threshold: int = 20) -> bool:
        return all(abs(c1 - c2) <= threshold for c1, c2 in zip(color1, color2))

    def check_animation_consistency(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        if len(frame_paths) < 2:
            return False, ['Need at least 2 frames'], {}

        errors = []
        warnings = []

        valid, color_results = self.check_color_consistency(frame_paths)
        if not valid:
            errors.extend(color_results.get('errors', []))

        valid, prop_results = self.check_proportion_consistency(frame_paths)
        if not prop_results.get('valid', True):
            errors.extend(prop_results.get('errors', []))

        valid, outline_results = self.check_outline_consistency(frame_paths)
        if not outline_results.get('valid', True):
            warnings.extend(outline_results.get('errors', []))

        silhouette_valid, _, silhouette_data = self.silhouette_validator.validate_animation_silhouettes(frame_paths)
        if not silhouette_valid:
            warnings.extend(silhouette_data.get('varying_frames', []))

        consistency_score = self.calculate_overall_consistency(frame_paths, color_results, prop_results, outline_results)

        result = {
            'color': color_results,
            'proportions': prop_results,
            'outline': outline_results,
            'silhouette': silhouette_data,
            'overall_score': consistency_score
        }

        return len(errors) == 0, errors + warnings, result

    def calculate_overall_consistency(self, frame_paths: List[str], color_results: Dict, prop_results: Dict, outline_results: Dict) -> float:
        scores = []

        if 'data' in color_results and 'consistency_score' in color_results['data']:
            scores.append(color_results['data']['consistency_score'])

        if 'data' in prop_results:
            prop_data = prop_results['data']
            width_consistency = 1.0 - min(prop_data.get('width_deviation', 0) / 64, 1.0)
            height_consistency = 1.0 - min(prop_data.get('height_deviation', 0) / 64, 1.0)
            scores.append((width_consistency + height_consistency) / 2)

        if 'data' in outline_results and 'thickness_variance' in outline_results['data']:
            thickness_consistency = 1.0 - min(outline_results['data']['thickness_variance'] / 2, 1.0)
            scores.append(thickness_consistency)

        return sum(scores) / len(scores) if scores else 0.0

    def get_consistency_report(self, frame_paths: List[str]) -> Dict:
        valid, errors, results = self.check_animation_consistency(frame_paths)

        report = {
            'frame_count': len(frame_paths),
            'overall_valid': valid,
            'consistency_score': results.get('overall_score', 0),
            'errors': errors,
            'checks': {
                'color': results.get('color', {}).get('valid', False),
                'proportions': results.get('proportions', {}).get('valid', False),
                'outline': results.get('outline', {}).get('valid', False)
            },
            'recommendations': []
        }

        if not report['checks']['color']:
            report['recommendations'].append("Consolidate color palette across frames")
        if not report['checks']['proportions']:
            report['recommendations'].append("Normalize character proportions across frames")
        if not report['checks']['outline']:
            report['recommendations'].append("Standardize outline thickness and color")

        return report