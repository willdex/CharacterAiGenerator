import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from .base_validator import BaseValidator


class OutlineValidator(BaseValidator):
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.min_thickness = self.config.get('min_thickness', 1)
        self.max_thickness = self.config.get('max_thickness', 3)
        self.expected_outline_color = self.config.get('outline_color', (26, 26, 26))

    def validate(self, image_path: str, metadata: Dict = None) -> Tuple[bool, List[str]]:
        self.clear()

        if not os.path.exists(image_path):
            self.errors.append(f"Image not found: {image_path}")
            return False, self.errors

        image = self.load_image(image_path)
        if image is None:
            return False, self.errors

        outline_thickness = self.measure_outline_thickness(image)
        if outline_thickness < self.min_thickness:
            self.errors.append(f"Outline too thin: {outline_thickness:.2f}px (min: {self.min_thickness})")
        if outline_thickness > self.max_thickness:
            self.errors.append(f"Outline too thick: {outline_thickness:.2f}px (max: {self.max_thickness})")

        color_match = self.check_outline_color(image)
        if not color_match:
            self.warnings.append("Outline color does not match expected")

        continuity = self.check_outline_continuity(image)
        if not continuity:
            self.errors.append("Outline has gaps or breaks")

        if metadata and 'outline' in metadata:
            expected_thickness = metadata['outline'].get('thickness', 1)
            if abs(outline_thickness - expected_thickness) > 1:
                self.warnings.append(f"Outline thickness differs from metadata: expected {expected_thickness}")

        return len(self.errors) == 0, self.errors

    def validate_spritesheet(self, spritesheet_path: str, frame_width: int, frame_height: int, frame_count: int) -> Tuple[bool, List[str], Dict]:
        self.clear()

        if not os.path.exists(spritesheet_path):
            self.errors.append(f"Spritesheet not found: {spritesheet_path}")
            return False, self.errors, {}

        spritesheet = self.load_image(spritesheet_path)
        if spritesheet is None:
            return False, self.errors, {}

        width = spritesheet.width
        height = spritesheet.height

        if width % frame_width != 0:
            self.errors.append(f"Width {width} not divisible by frame width {frame_width}")
        if height != frame_height:
            self.errors.append(f"Height {height} does not match frame height {frame_height}")

        frames = self.extract_frames(spritesheet, frame_width, frame_height, frame_count)

        outline_thicknesses = []
        outline_colors = []
        continuity_issues = 0

        for i, frame in enumerate(frames):
            thickness = self.measure_outline_thickness(frame)
            outline_thicknesses.append(thickness)

            color_match = self.check_outline_color(frame)
            outline_colors.append(color_match)

            if not self.check_outline_continuity(frame):
                continuity_issues += 1

        avg_thickness = sum(outline_thicknesses) / len(outline_thicknesses) if outline_thicknesses else 0
        consistent_colors = sum(1 for c in outline_colors if c) / len(outline_colors) if outline_colors else 0

        result = {
            'frame_count': len(frames),
            'avg_thickness': avg_thickness,
            'thickness_variance': self.calculate_variance(outline_thicknesses),
            'color_consistency': consistent_colors,
            'continuity_issues': continuity_issues,
            'valid_frames': len(frames)
        }

        return len(self.errors) == 0, self.errors, result

    def measure_outline_thickness(self, image: Image.Image) -> float:
        arr = self.get_image_array(image)

        if arr.shape[2] < 4:
            return 0.0

        alpha = arr[:, :, 3]
        outline_pixels = []

        for y in range(1, alpha.shape[0] - 1):
            for x in range(1, alpha.shape[1] - 1):
                if alpha[y, x] > 0:
                    neighbors = [
                        alpha[y-1, x], alpha[y+1, x],
                        alpha[y, x-1], alpha[y, x+1]
                    ]
                    transparent_neighbors = sum(1 for n in neighbors if n == 0)
                    if transparent_neighbors >= 1:
                        outline_pixels.append((x, y))

        if not outline_pixels:
            return 0.0

        total_thickness = 0
        count = 0

        for x, y in outline_pixels[:100]:
            thickness = 1
            for d in range(1, 5):
                if y - d >= 0 and alpha[y-d, x] > 0:
                    thickness += 1
                else:
                    break

            total_thickness += thickness
            count += 1

        return total_thickness / count if count > 0 else 0.0

    def check_outline_color(self, image: Image.Image) -> bool:
        arr = self.get_image_array(image)

        if arr.shape[2] < 4:
            return False

        alpha = arr[:, :, 3]
        outline_colors = []

        for y in range(1, alpha.shape[0] - 1):
            for x in range(1, alpha.shape[1] - 1):
                if alpha[y, x] > 0:
                    neighbors = [
                        alpha[y-1, x], alpha[y+1, x],
                        alpha[y, x-1], alpha[y, x+1]
                    ]
                    transparent_neighbors = sum(1 for n in neighbors if n == 0)
                    if transparent_neighbors >= 1 and arr.shape[2] >= 3:
                        outline_colors.append(tuple(arr[y, x, :3]))

        if not outline_colors:
            return False

        target = np.array(self.expected_outline_color)
        avg_outline = np.mean(outline_colors, axis=0)
        distance = np.linalg.norm(avg_outline - target)

        return distance < 30

    def extract_frames(self, spritesheet: Image.Image, frame_width: int, frame_height: int, frame_count: int) -> List[Image.Image]:
        frames = []
        cols = spritesheet.width // frame_width

        for i in range(min(frame_count, cols)):
            x = i * frame_width
            frame = spritesheet.crop((x, 0, x + frame_width, frame_height))
            frames.append(frame)

        return frames

    def calculate_variance(self, values: List[float]) -> float:
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return float(variance)

    def get_recommendations(self, validation_result: Dict) -> List[str]:
        recommendations = []

        avg_thickness = validation_result.get('avg_thickness', 0)
        if avg_thickness < self.min_thickness:
            recommendations.append("Increase outline thickness to meet minimum requirements")
        elif avg_thickness > self.max_thickness:
            recommendations.append("Reduce outline thickness to avoid chunky appearance")

        continuity = validation_result.get('continuity_issues', 0)
        if continuity > 0:
            recommendations.append(f"Fix {continuity} frames with broken outline continuity")

        color_consistency = validation_result.get('color_consistency', 0)
        if color_consistency < 0.8:
            recommendations.append("Normalize outline color across all frames")

        return recommendations