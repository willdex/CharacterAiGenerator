import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from .base_validator import BaseValidator


class SilhouetteValidator(BaseValidator):
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.silhouette_threshold = self.config.get('silhouette_threshold', 0.85)
        self.min_solid_pixels = self.config.get('min_solid_pixels', 500)

    def validate(self, image_path: str, metadata: Dict = None) -> Tuple[bool, List[str]]:
        self.clear()

        if not os.path.exists(image_path):
            self.errors.append(f"Image not found: {image_path}")
            return False, self.errors

        image = self.load_image(image_path)
        if image is None:
            return False, self.errors

        silhouette = self.get_silhouette(image)
        solid_ratio = self.calculate_solid_ratio(silhouette)

        if solid_ratio < 0.1:
            self.errors.append(f"Too few solid pixels: {solid_ratio:.2%} (sprite may be empty or corrupted)")

        if solid_ratio > 0.95:
            self.warnings.append(f"Very high solid ratio: {solid_ratio:.2%} (sprite may be too filled)")

        shape_score = self.analyze_shape_quality(silhouette)
        if shape_score < 0.5:
            self.errors.append(f"Poor silhouette shape quality: {shape_score:.2f}")

        if metadata and 'dimensions' in metadata:
            expected_width = metadata['dimensions'].get('width', 64)
            expected_height = metadata['dimensions'].get('height', 64)
            if image.width != expected_width or image.height != expected_height:
                self.warnings.append(f"Dimensions {image.width}x{image.height} differ from expected {expected_width}x{expected_height}")

        return len(self.errors) == 0, self.errors

    def validate_animation_silhouettes(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        self.clear()

        if len(frame_paths) < 2:
            self.errors.append("Need at least 2 frames for animation validation")
            return False, self.errors, {}

        silhouettes = []
        for path in frame_paths:
            if os.path.exists(path):
                img = self.load_image(path)
                if img:
                    silhouettes.append(self.get_silhouette(img))

        if len(silhouettes) < 2:
            self.errors.append("Not enough valid frames loaded")
            return False, self.errors, {}

        consistency_score = self.calculate_silhouette_consistency(silhouettes)

        frame_similarity = []
        for i in range(len(silhouettes)):
            similarities = []
            for j in range(len(silhouettes)):
                if i != j:
                    sim = self.compare_silhouettes(silhouettes[i], silhouettes[j])
                    similarities.append(sim)
            frame_similarity.append(sum(similarities) / len(similarities) if similarities else 0)

        avg_similarity = sum(frame_similarity) / len(frame_similarity) if frame_similarity else 0

        if consistency_score < self.silhouette_threshold:
            self.errors.append(f"Silhouette consistency too low: {consistency_score:.2f} (min: {self.silhouette_threshold})")

        varying_frames = []
        for i, sim in enumerate(frame_similarity):
            if sim < 0.7:
                varying_frames.append(i)

        if varying_frames:
            self.warnings.append(f"Frames with unusual silhouettes: {varying_frames}")

        result = {
            'consistency_score': consistency_score,
            'avg_similarity': avg_similarity,
            'frame_similarity': frame_similarity,
            'varying_frames': varying_frames,
            'total_frames': len(silhouettes)
        }

        return len(self.errors) == 0, self.errors, result

    def calculate_solid_ratio(self, silhouette: np.ndarray) -> float:
        total = silhouette.size
        solid = np.sum(silhouette)
        return solid / total if total > 0 else 0.0

    def analyze_shape_quality(self, silhouette: np.ndarray) -> float:
        rows = np.any(silhouette, axis=1)
        cols = np.any(silhouette, axis=0)

        if not np.any(rows) or not np.any(cols):
            return 0.0

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        height = y_max - y_min + 1
        width = x_max - x_min + 1

        if height == 0 or width == 0:
            return 0.0

        bounding_area = height * width
        solid_pixels = np.sum(silhouette[y_min:y_max+1, x_min:x_max+1])

        area_ratio = solid_pixels / bounding_area if bounding_area > 0 else 0

        aspect_ratio = width / height if height > 0 else 0
        aspect_score = 1.0 - abs(0.5 - aspect_ratio) if 0.2 <= aspect_ratio <= 2.0 else aspect_ratio

        return (area_ratio * 0.6 + aspect_score * 0.4)

    def calculate_silhouette_consistency(self, silhouettes: List[np.ndarray]) -> float:
        if len(silhouettes) < 2:
            return 1.0

        similarities = []
        for i in range(len(silhouettes)):
            for j in range(i + 1, len(silhouettes)):
                sim = self.compare_silhouettes(silhouettes[i], silhouettes[j])
                similarities.append(sim)

        return sum(similarities) / len(similarities) if similarities else 0.0

    def compare_silhouettes(self, silhouette1: np.ndarray, silhouette2: np.ndarray) -> float:
        if silhouette1.shape != silhouette2.shape:
            silhouette2 = self.resize_silhouette(silhouette2, silhouette1.shape)

        intersection = np.sum(silhouette1 & silhouette2)
        union = np.sum(silhouette1 | silhouette2)

        if union == 0:
            return 0.0

        iou = intersection / union

        difference = np.sum(silhouette1 != silhouette2)
        total = silhouette1.size

        hamming = difference / total if total > 0 else 0

        return (iou * 0.7 + (1 - hamming) * 0.3)

    def resize_silhouette(self, silhouette: np.ndarray, target_shape: tuple) -> np.ndarray:
        img = Image.fromarray((silhouette * 255).astype(np.uint8), mode='L')
        resized = img.resize((target_shape[1], target_shape[0]), Image.NEAREST)
        return np.array(resized) > 127

    def get_character_outline(self, silhouette: np.ndarray) -> Dict:
        rows = np.any(silhouette, axis=1)
        cols = np.any(silhouette, axis=0)

        if not np.any(rows) or not np.any(cols):
            return {}

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        return {
            'top': int(y_min),
            'bottom': int(y_max),
            'left': int(x_min),
            'right': int(x_max),
            'width': int(x_max - x_min + 1),
            'height': int(y_max - y_min + 1),
            'center_x': int((x_min + x_max) / 2),
            'center_y': int((y_min + y_max) / 2)
        }

    def detect_limbs(self, silhouette: np.ndarray) -> List[Dict]:
        outline = self.get_character_outline(silhouette)
        if not outline:
            return []

        limbs = []

        height = outline['height']
        width = outline['width']

        left_arm_region = silhouette[outline['top']:outline['top'] + height//2, outline['left']:outline['left'] + width//3]
        right_arm_region = silhouette[outline['top']:outline['top'] + height//2, outline['right'] - width//3:outline['right']]

        if np.sum(left_arm_region) > 50:
            limbs.append({'type': 'left_arm', 'solid_ratio': np.sum(left_arm_region) / left_arm_region.size})
        if np.sum(right_arm_region) > 50:
            limbs.append({'type': 'right_arm', 'solid_ratio': np.sum(right_arm_region) / right_arm_region.size})

        left_leg_region = silhouette[outline['top'] + height//2:outline['bottom'], outline['left']:outline['left'] + width//3]
        right_leg_region = silhouette[outline['top'] + height//2:outline['bottom'], outline['right'] - width//3:outline['right']]

        if np.sum(left_leg_region) > 50:
            limbs.append({'type': 'left_leg', 'solid_ratio': np.sum(left_leg_region) / left_leg_region.size})
        if np.sum(right_leg_region) > 50:
            limbs.append({'type': 'right_leg', 'solid_ratio': np.sum(right_leg_region) / right_leg_region.size})

        return limbs

    def get_recommendations(self, validation_result: Dict) -> List[str]:
        recommendations = []

        consistency = validation_result.get('consistency_score', 0)
        if consistency < self.silhouette_threshold:
            recommendations.append("Adjust animation frames to maintain consistent silhouette shapes")

        varying = validation_result.get('varying_frames', [])
        if varying:
            recommendations.append(f"Review frames {varying} - they have significantly different silhouettes from the norm")

        avg_sim = validation_result.get('avg_similarity', 0)
        if avg_sim < 0.7:
            recommendations.append("Animation frames show high variation - ensure character proportions remain consistent")

        return recommendations