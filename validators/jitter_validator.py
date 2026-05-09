import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from .base_validator import BaseValidator


class JitterValidator(BaseValidator):
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.max_jitter_threshold = self.config.get('max_jitter_threshold', 2.0)
        self.max_offset_pixels = self.config.get('max_offset_pixels', 3)

    def validate(self, image_path: str, metadata: Dict = None) -> Tuple[bool, List[str]]:
        self.clear()

        if not os.path.exists(image_path):
            self.errors.append(f"Image not found: {image_path}")
            return False, self.errors

        image = self.load_image(image_path)
        if image is None:
            return False, self.errors

        jitter = self.measure_single_frame_jitter(image)

        if jitter > self.max_jitter_threshold:
            self.errors.append(f"Frame jitter detected: {jitter:.2f}px (max: {self.max_jitter_threshold})")

        offset_x, offset_y = self.check_frame_offset(image)
        if abs(offset_x) > self.max_offset_pixels or abs(offset_y) > self.max_offset_pixels:
            self.errors.append(f"Frame offset detected: ({offset_x:.1f}, {offset_y:.1f})px")

        return len(self.errors) == 0, self.errors

    def validate_frames(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        self.clear()

        if len(frame_paths) < 2:
            self.errors.append("Need at least 2 frames to validate jitter")
            return False, self.errors, {}

        frames = []
        for path in frame_paths:
            if os.path.exists(path):
                img = self.load_image(path)
                if img:
                    frames.append(img)

        if len(frames) < 2:
            self.errors.append("Not enough valid frames loaded")
            return False, self.errors, {}

        overall_jitter = self.measure_jitter(frames)
        frame_data = self.analyze_frame_alignment(frames)

        if overall_jitter > self.max_jitter_threshold:
            self.errors.append(f"Animation jitter too high: {overall_jitter:.2f}px")

        issues = frame_data.get('issues', [])
        for issue in issues:
            self.warnings.append(issue)

        result = {
            'overall_jitter': overall_jitter,
            'max_allowed': self.max_jitter_threshold,
            'frame_count': len(frames),
            'frame_data': frame_data
        }

        return len(self.errors) == 0, self.errors, result

    def measure_single_frame_jitter(self, image: Image.Image) -> float:
        arr = self.get_image_array(image)
        alpha = arr[:, :, 3] > 0

        rows = np.any(alpha, axis=1)
        cols = np.any(alpha, axis=0)

        if not np.any(rows) or not np.any(cols):
            return 0.0

        center_y = np.where(rows)[0].mean()
        center_x = np.where(cols)[0].mean()

        height, width = arr.shape[:2]
        expected_center_y = height / 2
        expected_center_x = width / 2

        jitter_y = abs(center_y - expected_center_y)
        jitter_x = abs(center_x - expected_center_x)

        return float(jitter_x + jitter_y)

    def check_frame_offset(self, image: Image.Image) -> Tuple[float, float]:
        arr = self.get_image_array(image)
        alpha = arr[:, :, 3] > 0

        rows = np.any(alpha, axis=1)
        cols = np.any(alpha, axis=0)

        if not np.any(rows) or not np.any(cols):
            return 0.0, 0.0

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        height, width = arr.shape[:2]

        sprite_height = y_max - y_min
        sprite_width = x_max - x_min

        expected_y = (height - sprite_height) / 2
        expected_x = (width - sprite_width) / 2

        actual_center_y = y_min + sprite_height / 2
        actual_center_x = x_min + sprite_width / 2

        offset_y = actual_center_y - expected_y
        offset_x = actual_center_x - expected_x

        return float(offset_x), float(offset_y)

    def analyze_frame_alignment(self, frames: List[Image.Image]) -> Dict:
        centers = []
        bounds = []

        for frame in frames:
            arr = self.get_image_array(frame)
            alpha = arr[:, :, 3] > 0

            rows = np.any(alpha, axis=1)
            cols = np.any(alpha, axis=0)

            if np.any(rows) and np.any(cols):
                y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
                x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()
                center_y = (y_min + y_max) / 2
                center_x = (x_min + x_max) / 2

                centers.append((center_x, center_y))
                bounds.append({
                    'y_min': y_min, 'y_max': y_max,
                    'x_min': x_min, 'x_max': x_max,
                    'width': x_max - x_min,
                    'height': y_max - y_min
                })

        issues = []
        frame_data = []

        if len(centers) > 1:
            avg_center_x = sum(c[0] for c in centers) / len(centers)
            avg_center_y = sum(c[1] for c in centers) / len(centers)

            for i, (center, bound) in enumerate(zip(centers, bounds)):
                offset_x = center[0] - avg_center_x
                offset_y = center[1] - avg_center_y

                frame_info = {
                    'frame': i,
                    'center': center,
                    'offset_x': offset_x,
                    'offset_y': offset_y,
                    'size': (bound['width'], bound['height'])
                }

                if abs(offset_x) > self.max_offset_pixels or abs(offset_y) > self.max_offset_pixels:
                    issues.append(f"Frame {i}: offset ({offset_x:.1f}, {offset_y:.1f})px")

                frame_data.append(frame_info)

        return {
            'centers': centers,
            'bounds': bounds,
            'frame_data': frame_data,
            'issues': issues
        }

    def calculate_foot_placement_variance(self, frames: List[Image.Image]) -> float:
        foot_positions = []

        for frame in frames:
            arr = self.get_image_array(frame)
            alpha = arr[:, :, 3] > 0

            rows = np.any(alpha, axis=1)
            if np.any(rows):
                bottom_y = np.where(rows)[0].max()
                foot_positions.append(bottom_y)

        if len(foot_positions) < 2:
            return 0.0

        return float(np.var(foot_positions))

    def get_recommendations(self, validation_result: Dict) -> List[str]:
        recommendations = []
        jitter = validation_result.get('overall_jitter', 0)

        if jitter > self.max_jitter_threshold:
            recommendations.append("Reduce animation jitter by aligning all frames to a common center")
            recommendations.append("Use baseline alignment for feet placement")

        frame_data = validation_result.get('frame_data', {})
        issues = frame_data.get('issues', [])

        if any('offset' in issue.lower() for issue in issues):
            recommendations.append("Adjust sprite anchor points to ensure consistent positioning")

        return recommendations