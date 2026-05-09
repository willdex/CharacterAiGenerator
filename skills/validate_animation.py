import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np


class ValidateAnimationSkill:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.jitter_threshold = self.config.get('jitter_threshold', 2.0)
        self.silhouette_threshold = self.config.get('silhouette_threshold', 0.85)
        self.frame_count_tolerance = self.config.get('frame_count_tolerance', 2)

    def validate_animation(self, animation_data: Dict) -> Tuple[bool, List[str], Dict]:
        errors = []
        warnings = []

        required_fields = ['frames', 'type', 'fps']
        for field in required_fields:
            if field not in animation_data:
                errors.append(f"Missing required field: {field}")

        if 'frames' in animation_data:
            frame_paths = animation_data['frames']
            if len(frame_paths) < 2:
                errors.append("Animation needs at least 2 frames")

            valid_frames = [f for f in frame_paths if os.path.exists(f)]
            if len(valid_frames) < len(frame_paths):
                missing = len(frame_paths) - len(valid_frames)
                warnings.append(f"{missing} frame(s) not found")

            if valid_frames:
                timing_errors = self.validate_frame_timing(valid_frames, animation_data.get('fps', 8))
                if timing_errors:
                    warnings.extend(timing_errors)

                jitter_errors = self.check_jitter(valid_frames)
                if jitter_errors:
                    warnings.extend(jitter_errors)

                silhouette_valid, silhouette_errors, silhouette_data = self.validate_silhouettes(valid_frames)
                if not silhouette_valid:
                    warnings.extend(silhouette_errors)

        expected_frames = animation_data.get('expected_frames', 0)
        actual_frames = len(animation_data.get('frames', []))
        if expected_frames > 0 and abs(expected_frames - actual_frames) > self.frame_count_tolerance:
            warnings.append(f"Frame count differs from standard: expected ~{expected_frames}, got {actual_frames}")

        cycle_complete = animation_data.get('metadata', {}).get('cycle_complete', False)
        if not cycle_complete and animation_data.get('loop', True):
            warnings.append("Animation is marked as looping but may not loop smoothly")

        result = {
            'valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings,
            'frame_count': len(animation_data.get('frames', [])),
            'expected_frame_count': expected_frames,
            'loop': animation_data.get('loop', True)
        }

        if 'metadata' in animation_data:
            result['metadata'] = animation_data['metadata']

        return len(errors) == 0, errors + warnings, result

    def validate_frame_timing(self, frame_paths: List[str], fps: int) -> List[str]:
        errors = []

        if len(frame_paths) < 2:
            return errors

        file_times = []
        for path in frame_paths:
            if os.path.exists(path):
                stat = os.stat(path)
                file_times.append(stat.st_mtime)

        time_deltas = [file_times[i+1] - file_times[i] for i in range(len(file_times) - 1)]

        if time_deltas:
            avg_delta = sum(time_deltas) / len(time_deltas)
            variance = sum((d - avg_delta) ** 2 for d in time_deltas) / len(time_deltas)

            if variance > 0.5:
                errors.append(f"High frame timing variance detected: {variance:.3f}s")

        return errors

    def check_jitter(self, frame_paths: List[str]) -> List[str]:
        errors = []

        if len(frame_paths) < 2:
            return errors

        centers = []
        for path in frame_paths:
            center = self.get_sprite_center(path)
            if center:
                centers.append(center)

        if len(centers) < 2:
            return errors

        ref_x = sum(c[0] for c in centers) / len(centers)
        ref_y = sum(c[1] for c in centers) / len(centers)

        max_offset = 0
        worst_frame = -1

        for i, center in enumerate(centers):
            offset = np.sqrt((center[0] - ref_x) ** 2 + (center[1] - ref_y) ** 2)
            if offset > max_offset:
                max_offset = offset
                worst_frame = i

        if max_offset > self.jitter_threshold:
            errors.append(f"Jitter detected: max offset {max_offset:.2f}px (frame {worst_frame})")

        return errors

    def get_sprite_center(self, image_path: str) -> Optional[Tuple[int, int]]:
        if not os.path.exists(image_path):
            return None

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        if not np.any(mask):
            return None

        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        return ((x_min + x_max) // 2, (y_min + y_max) // 2)

    def validate_silhouettes(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        errors = []

        if len(frame_paths) < 2:
            return True, [], {'message': 'Need at least 2 frames'}

        silhouettes = []
        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path).convert('RGBA')
                arr = np.array(img)
                alpha = arr[:, :, 3]
                silhouette = alpha > 127
                silhouettes.append(silhouette)

        if len(silhouettes) < 2:
            return True, [], {}

        reference = silhouettes[0]
        similarities = []

        for i, silhouette in enumerate(silhouettes[1:], 1):
            sim = self.compare_silhouette(reference, silhouette)
            similarities.append((i, sim))

        avg_similarity = sum(s for _, s in similarities) / len(similarities) if similarities else 0

        low_sim_frames = [i for i, s in similarities if s < self.silhouette_threshold]

        if avg_similarity < self.silhouette_threshold:
            errors.append(f"Low silhouette consistency: {avg_similarity:.0%} (min: {self.silhouette_threshold:.0%})")
        if low_sim_frames:
            errors.append(f"Frames with unusual silhouettes: {low_sim_frames}")

        return len(errors) == 0, errors, {
            'avg_similarity': avg_similarity,
            'low_similarity_frames': low_sim_frames,
            'threshold': self.silhouette_threshold
        }

    def compare_silhouette(self, silhouette1: np.ndarray, silhouette2: np.ndarray) -> float:
        if silhouette1.shape != silhouette2.shape:
            target_shape = (max(silhouette1.shape[0], silhouette2.shape[0]),
                           max(silhouette1.shape[1], silhouette2.shape[1]))

            if silhouette1.shape != target_shape:
                img1 = Image.fromarray((silhouette1 * 255).astype(np.uint8), mode='L')
                silhouette1 = np.array(img1.resize((target_shape[1], target_shape[0]), Image.NEAREST)) > 127

            if silhouette2.shape != target_shape:
                img2 = Image.fromarray((silhouette2 * 255).astype(np.uint8), mode='L')
                silhouette2 = np.array(img2.resize((target_shape[1], target_shape[0]), Image.NEAREST)) > 127

        intersection = np.sum(silhouette1 & silhouette2)
        union = np.sum(silhouette1 | silhouette2)

        if union == 0:
            return 0.0

        iou = intersection / union

        return iou

    def validate_frame_order(self, animation_data: Dict) -> Tuple[bool, List[str]]:
        errors = []

        if len(animation_data.get('frames', [])) < 2:
            return True, []

        frames = animation_data['frames']

        if not all(os.path.exists(f) for f in frames):
            errors.append("Some frames are missing")

        file_times = []
        for path in frames:
            if os.path.exists(path):
                stat = os.stat(path)
                file_times.append(stat.st_mtime)

        if file_times:
            is_sorted = all(file_times[i] <= file_times[i+1] for i in range(len(file_times)-1))
            if not is_sorted:
                errors.append("Frames are not in chronological order")

        return len(errors) == 0, errors

    def validate_dimensions(self, animation_data: Dict) -> Tuple[bool, List[str]]:
        errors = []

        frames = animation_data.get('frames', [])
        if not frames:
            return True, []

        expected_width = animation_data.get('frame_width', 64)
        expected_height = animation_data.get('frame_height', 64)

        wrong_dim_frames = []
        for i, path in enumerate(frames):
            if os.path.exists(path):
                img = Image.open(path)
                if img.width != expected_width or img.height != expected_height:
                    wrong_dim_frames.append(i)

        if wrong_dim_frames:
            errors.append(f"Frames with wrong dimensions: {wrong_dim_frames}")

        return len(errors) == 0, errors

    def validate_all(self, animation_data: Dict) -> Dict:
        timing_valid, timing_errors, _ = self.validate_animation(animation_data)

        order_valid, order_errors = self.validate_frame_order(animation_data)

        dims_valid, dims_errors = self.validate_dimensions(animation_data)

        all_errors = timing_errors + order_errors + dims_errors
        all_warnings = []

        return {
            'valid': timing_valid and order_valid and dims_valid,
            'errors': all_errors,
            'warnings': all_warnings,
            'checks': {
                'timing': timing_valid,
                'order': order_valid,
                'dimensions': dims_valid
            }
        }

    def generate_validation_report(self, animation_data: Dict) -> Dict:
        valid, errors, result = self.validate_animation(animation_data)

        report = {
            'animation_type': animation_data.get('type', 'unknown'),
            'frame_count': len(animation_data.get('frames', [])),
            'overall_valid': valid,
            'errors': errors,
            'warnings': result.get('warnings', []),
            'recommendations': []
        }

        if not valid:
            if any('jitter' in e.lower() for e in errors):
                report['recommendations'].append("Run alignment correction to reduce jitter")
            if any('silhouette' in e.lower() for e in errors):
                report['recommendations'].append("Review frame poses for consistency")
            if any('timing' in e.lower() for e in errors):
                report['recommendations'].append("Ensure frames are exported in correct order")

        return report