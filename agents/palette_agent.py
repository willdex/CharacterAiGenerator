import os
from typing import Dict, List, Tuple, Optional, Set
from PIL import Image
import numpy as np
from collections import Counter


class PaletteAgent:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.max_colors = self.config.get('max_colors', 16)
        self.color_similarity_threshold = self.config.get('color_similarity_threshold', 20)
        self.transparent_alpha = self.config.get('transparent_alpha', True)

    def extract_palette(self, image_path: str) -> List[Tuple[int, int, int]]:
        if not os.path.exists(image_path):
            return []

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127 if self.transparent_alpha else np.ones_like(alpha, dtype=bool)

        pixels = arr[mask]
        colors = [tuple(p[:3]) for p in pixels]

        color_counts = Counter(colors)
        palette = [color for color, _ in color_counts.most_common(self.max_colors)]

        return palette

    def extract_palette_with_alpha(self, image_path: str) -> List[Tuple[int, int, int, int]]:
        if not os.path.exists(image_path):
            return []

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127 if self.transparent_alpha else np.ones_like(alpha, dtype=bool)

        pixels = arr[mask]
        colors = [tuple(p) for p in pixels]

        color_counts = Counter(colors)
        palette = [color for color, _ in color_counts.most_common(self.max_colors)]

        return palette

    def reduce_palette(self, image_path: str, target_colors: int = 8) -> Image.Image:
        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127 if self.transparent_alpha else np.ones_like(alpha, dtype=bool)

        pixels = arr[mask]
        colors = [tuple(p[:3]) for p in pixels]

        color_counts = Counter(colors)
        top_colors = [color for color, _ in color_counts.most_common(target_colors)]

        palette_map = {}
        for color in colors:
            nearest = self.find_nearest_color(color, top_colors)
            palette_map[color] = nearest

        result = arr.copy()
        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if mask[y, x]:
                    original = tuple(arr[y, x, :3])
                    result[y, x, :3] = palette_map[original]

        return Image.fromarray(result, mode='RGBA')

    def find_nearest_color(self, color: Tuple[int, int, int], palette: List[Tuple[int, int, int]]) -> Tuple[int, int, int]:
        if not palette:
            return color

        distances = [self.color_distance(color, p) for p in palette]
        return palette[np.argmin(distances)]

    def color_distance(self, c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
        return np.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))

    def compare_palettes(self, palette1: List[Tuple[int, int, int]], palette2: List[Tuple[int, int, int]]) -> float:
        if not palette1 or not palette2:
            return 0.0

        distances = []
        for c1 in palette1:
            min_dist = min(self.color_distance(c1, c2) for c2 in palette2)
            distances.append(min_dist)

        return 1.0 - (sum(distances) / len(distances) / (255 * np.sqrt(3)))

    def swap_palette(self, image_path: str, source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]]) -> Image.Image:
        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127 if self.transparent_alpha else np.ones_like(alpha, dtype=bool)

        color_map = {}
        for src in source_palette:
            min_dist_idx = np.argmin([self.color_distance(src, tgt) for tgt in target_palette])
            color_map[src] = target_palette[min_dist_idx]

        result = arr.copy()
        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if mask[y, x]:
                    original = tuple(arr[y, x, :3])
                    if original in color_map:
                        result[y, x, :3] = color_map[original]

        return Image.fromarray(result, mode='RGBA')

    def create_color_profile(self, sprite_data: Dict) -> Dict:
        profile = {
            'primary_colors': [],
            'secondary_colors': [],
            'outline_colors': [],
            'skin_tones': [],
            'total_unique': 0
        }

        if 'palette' in sprite_data:
            palette = sprite_data['palette']
            profile['total_unique'] = len(palette)

            if len(palette) > 0:
                profile['primary_colors'] = palette[:3]

            if len(palette) > 3:
                profile['secondary_colors'] = palette[3:6]

            dark_colors = [c for c in palette if max(c) < 100]
            if dark_colors:
                profile['outline_colors'] = dark_colors[:2]

            skin_range = [(180, 140, 110), (220, 180, 150), (150, 100, 80)]
            for color in palette:
                if any(self.color_distance(color, skin) < 50 for skin in skin_range):
                    profile['skin_tones'].append(color)

        return profile

    def apply_palette_swap_animation(self, frames: List[str], source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]], output_dir: str) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        output_frames = []
        for i, frame_path in enumerate(frames):
            if os.path.exists(frame_path):
                swapped = self.swap_palette(frame_path, source_palette, target_palette)
                output_path = os.path.join(output_dir, f'swapped_{i:03d}.png')
                swapped.save(output_path)
                output_frames.append(output_path)

        return output_frames

    def validate_palette_animation_consistency(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        errors = []

        if len(frame_paths) < 2:
            errors.append("Need at least 2 frames for palette consistency check")
            return False, errors, {}

        palettes = []
        for path in frame_paths:
            if os.path.exists(path):
                palette = self.extract_palette(path)
                if palette:
                    palettes.append(palette)

        if len(palettes) < 2:
            errors.append("Not enough valid frames with palettes")
            return False, errors, {}

        reference = palettes[0]
        consistencies = []

        for i, palette in enumerate(palettes[1:], 1):
            similarity = self.compare_palettes(reference, palette)
            consistencies.append(similarity)

        avg_consistency = sum(consistencies) / len(consistencies) if consistencies else 0

        low_consistency_frames = []
        for i, sim in enumerate(consistencies):
            if sim < 0.7:
                low_consistency_frames.append(i + 1)

        if avg_consistency < 0.8:
            errors.append(f"Low palette consistency: {avg_consistency:.0%} (threshold: 80%)")
        if low_consistency_frames:
            errors.append(f"Frames with unusual palettes: {low_consistency_frames}")

        result = {
            'avg_consistency': avg_consistency,
            'frame_consistencies': consistencies,
            'low_consistency_frames': low_consistency_frames,
            'palette_count': len(palettes)
        }

        return len(errors) == 0, errors, result

    def generate_palette_report(self, frame_paths: List[str]) -> Dict:
        all_colors = set()
        frame_palettes = []

        for path in frame_paths:
            if os.path.exists(path):
                palette = self.extract_palette(path)
                if palette:
                    frame_palettes.append(palette)
                    all_colors.update(palette)

        common_colors = []
        if frame_palettes:
            for color in frame_palettes[0]:
                if all(color in p for p in frame_palettes):
                    common_colors.append(color)

        report = {
            'total_frames': len(frame_palettes),
            'total_unique_colors': len(all_colors),
            'common_colors': common_colors,
            'common_color_count': len(common_colors),
            'per_frame_palettes': frame_palettes
        }

        return report