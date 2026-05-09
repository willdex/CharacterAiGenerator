import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from .base_validator import BaseValidator


class PaletteValidator(BaseValidator):
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.max_colors = self.config.get('max_colors', 16)
        self.tolerance = self.config.get('tolerance', 10)

    def validate(self, image_path: str, metadata: Dict = None) -> Tuple[bool, List[str]]:
        self.clear()

        if not os.path.exists(image_path):
            self.errors.append(f"Image not found: {image_path}")
            return False, self.errors

        image = self.load_image(image_path)
        if image is None:
            return False, self.errors

        palette = self.extract_palette(image, self.max_colors)
        color_issues = self.check_color_consistency(palette)

        for issue in color_issues:
            self.errors.append(issue)

        if metadata and 'colors' in metadata:
            expected = metadata['colors']
            palette_match = self.compare_palette_with_metadata(palette, expected)
            if not palette_match:
                self.errors.append("Palette does not match expected colors from metadata")

        return len(self.errors) == 0, self.errors

    def validate_animation_palette(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        self.clear()

        if len(frame_paths) < 1:
            self.errors.append("No frames provided")
            return False, self.errors, {}

        all_palettes = []
        frame_palettes = []

        for path in frame_paths:
            if os.path.exists(path):
                img = self.load_image(path)
                if img:
                    pal = self.extract_palette(img, self.max_colors)
                    all_palettes.extend(pal)
                    frame_palettes.append(pal)

        if not all_palettes:
            self.errors.append("No valid frames loaded")
            return False, self.errors, {}

        unique_palette = list(set(all_palettes))

        palette_variance = self.calculate_palette_variance(frame_palettes)

        if palette_variance > self.tolerance:
            self.errors.append(f"Palette variance too high: {palette_variance:.2f}")

        similar_count = self.count_similar_colors(unique_palette)
        if similar_count > self.max_colors * 0.5:
            self.warnings.append(f"Many similar colors detected: {similar_count}")

        result = {
            'unique_colors': len(unique_palette),
            'total_frames': len(frame_palettes),
            'palette_variance': palette_variance,
            'similar_colors': similar_count
        }

        return len(self.errors) == 0, self.errors, result

    def check_color_consistency(self, palette: List[tuple]) -> List[str]:
        issues = []

        if len(palette) > self.max_colors:
            issues.append(f"Too many colors: {len(palette)} (max: {self.max_colors})")

        similar = self.count_similar_colors(palette)
        if similar > 0:
            issues.append(f"Found {similar} similar/near-duplicate colors that should be consolidated")

        return issues

    def compare_palette_with_metadata(self, palette: List[tuple], metadata_colors: Dict) -> bool:
        if not metadata_colors:
            return True

        expected = []
        for color_list in metadata_colors.values():
            if isinstance(color_list, list):
                expected.extend(color_list)

        if not expected:
            return True

        expected_tuples = []
        for color in expected:
            if isinstance(color, str):
                if color.startswith('#') and len(color) == 7:
                    r = int(color[1:3], 16)
                    g = int(color[3:5], 16)
                    b = int(color[5:7], 16)
                    expected_tuples.append((r, g, b))
            elif isinstance(color, (list, tuple)) and len(color) >= 3:
                expected_tuples.append((color[0], color[1], color[2]))

        if not expected_tuples:
            return True

        palette_set = set(palette)
        expected_set = set(expected_tuples)

        overlap = len(palette_set & expected_set)
        total_expected = len(expected_set)

        if total_expected > 0:
            match_ratio = overlap / total_expected
            return match_ratio >= 0.7

        return True

    def calculate_palette_variance(self, frame_palettes: List[List[tuple]]) -> float:
        if len(frame_palettes) < 2:
            return 0.0

        all_colors = set()
        for palette in frame_palettes:
            all_colors.update(palette)

        color_frequency = {}
        for palette in frame_palettes:
            for color in palette:
                color_frequency[color] = color_frequency.get(color, 0) + 1

        variance = 0
        for color, freq in color_frequency.items():
            expected_freq = len(frame_palettes) / len(all_colors) if len(all_colors) > 0 else 0
            variance += abs(freq - expected_freq)

        return float(variance)

    def count_similar_colors(self, palette: List[tuple]) -> int:
        similar = 0
        for i, color1 in enumerate(palette):
            for color2 in palette[i+1:]:
                if self.colors_similar(color1, color2):
                    similar += 1
        return similar

    def colors_similar(self, color1: tuple, color2: tuple, threshold: int = None) -> bool:
        if threshold is None:
            threshold = self.tolerance

        dr = abs(color1[0] - color2[0])
        dg = abs(color1[1] - color2[1])
        db = abs(color1[2] - color2[2])

        return max(dr, dg, db) <= threshold

    def normalize_palette(self, palette: List[tuple]) -> List[tuple]:
        normalized = []
        for color in palette:
            found = False
            for norm_color in normalized:
                if self.colors_similar(color, norm_color):
                    found = True
                    break
            if not found:
                normalized.append(color)
        return normalized

    def get_recommendations(self, validation_result: Dict) -> List[str]:
        recommendations = []

        variance = validation_result.get('palette_variance', 0)
        if variance > self.tolerance:
            recommendations.append("Normalize palette across all frames to reduce color variance")

        similar = validation_result.get('similar_colors', 0)
        if similar > self.max_colors * 0.3:
            recommendations.append("Consolidate similar colors to create a unified palette")

        unique = validation_result.get('unique_colors', 0)
        if unique > self.max_colors:
            recommendations.append(f"Reduce color count from {unique} to {self.max_colors} for consistency")

        return recommendations