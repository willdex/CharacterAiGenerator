import os
import json
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from collections import Counter


class PaletteSwapSkill:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.color_similarity_threshold = self.config.get('color_similarity_threshold', 30)

    def swap_palette(self, image_path: str, source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]], output_path: str = None) -> Image.Image:
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        color_map = self.create_color_mapping(source_palette, target_palette)

        result = arr.copy()
        height, width = arr.shape[:2]

        for y in range(height):
            for x in range(width):
                alpha = arr[y, x, 3]
                if alpha > 0:
                    original_color = tuple(arr[y, x, :3])
                    if original_color in color_map:
                        result[y, x, :3] = color_map[original_color]

        result_img = Image.fromarray(result, mode='RGBA')

        if output_path:
            result_img.save(output_path)

        return result_img

    def create_color_mapping(self, source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]]) -> Dict[Tuple[int, int, int], Tuple[int, int, int]]:
        mapping = {}

        for src_color in source_palette:
            nearest_target = self.find_nearest_color(src_color, target_palette)
            mapping[src_color] = nearest_target

        return mapping

    def find_nearest_color(self, color: Tuple[int, int, int], palette: List[Tuple[int, int, int]]) -> Tuple[int, int, int]:
        if not palette:
            return color

        min_distance = float('inf')
        nearest = palette[0]

        for target_color in palette:
            distance = self.color_distance(color, target_color)
            if distance < min_distance:
                min_distance = distance
                nearest = target_color

        return nearest

    def color_distance(self, c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
        return np.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))

    def swap_animation_palette(self, frame_paths: List[str], source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]], output_dir: str) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        output_frames = []

        for i, frame_path in enumerate(frame_paths):
            if os.path.exists(frame_path):
                output_path = os.path.join(output_dir, f'swapped_{i:03d}.png')
                swapped = self.swap_palette(frame_path, source_palette, target_palette, output_path)
                output_frames.append(output_path)

        return output_frames

    def extract_palette_from_image(self, image_path: str, max_colors: int = 16, transparent_threshold: int = 127) -> List[Tuple[int, int, int]]:
        if not os.path.exists(image_path):
            return []

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > transparent_threshold

        pixels = arr[mask]
        colors = [tuple(p[:3]) for p in pixels]

        color_counts = Counter(colors)
        palette = [color for color, _ in color_counts.most_common(max_colors)]

        return palette

    def swap_to_known_palette(self, image_path: str, palette_name: str, output_path: str = None) -> Image.Image:
        known_palettes = {
            'golden': [
                (255, 215, 0), (238, 201, 0), (255, 228, 0), (255, 236, 0),
                (139, 90, 43), (101, 67, 33), (160, 82, 45), (185, 110, 60)
            ],
            'shadow': [
                (30, 30, 30), (50, 50, 50), (70, 70, 70), (90, 90, 90),
                (20, 20, 20), (40, 40, 40), (60, 60, 60), (80, 80, 80)
            ],
            'forest': [
                (34, 139, 34), (0, 100, 0), (0, 128, 0), (50, 205, 50),
                (101, 67, 33), (139, 90, 43), (160, 82, 45), (107, 142, 35)
            ],
            'fire': [
                (255, 69, 0), (255, 99, 71), (255, 140, 0), (255, 160, 0),
                (178, 34, 34), (139, 0, 0), (165, 42, 42), (128, 0, 0)
            ],
            'ice': [
                (173, 216, 230), (135, 206, 250), (176, 224, 230), (240, 248, 255),
                (70, 130, 180), (100, 149, 237), (65, 105, 225), (138, 43, 226)
            ],
            'royal': [
                (65, 105, 225), (75, 0, 130), (106, 90, 205), (123, 104, 238),
                (139, 0, 139), (148, 0, 211), (186, 85, 211), (216, 191, 216)
            ]
        }

        if palette_name not in known_palettes:
            raise ValueError(f"Unknown palette: {palette_name}. Available: {list(known_palettes.keys())}")

        source_palette = self.extract_palette_from_image(image_path)
        target_palette = known_palettes[palette_name]

        return self.swap_palette(image_path, source_palette, target_palette, output_path)

    def create_palette_mapping(self, source_image_path: str, target_palette_name: str = None, custom_target: List[Tuple[int, int, int]] = None) -> Dict:
        source_palette = self.extract_palette_from_image(source_image_path)

        if target_palette_name:
            known_palettes = {
                'golden': [(255, 215, 0), (238, 201, 0), (255, 228, 0)],
                'shadow': [(30, 30, 30), (50, 50, 50), (70, 70, 70)],
                'forest': [(34, 139, 34), (0, 100, 0), (0, 128, 0)],
                'fire': [(255, 69, 0), (255, 99, 71), (255, 140, 0)],
                'ice': [(173, 216, 230), (135, 206, 250), (240, 248, 255)],
                'royal': [(65, 105, 225), (75, 0, 130), (106, 90, 205)]
            }
            target_palette = known_palettes.get(target_palette_name, [])
        elif custom_target:
            target_palette = custom_target
        else:
            target_palette = source_palette

        color_map = {}
        for src_color in source_palette:
            nearest = self.find_nearest_color(src_color, target_palette)
            color_map[src_color] = nearest

        return {
            'source_palette': source_palette,
            'target_palette': target_palette,
            'color_map': color_map
        }

    def batch_swap_palettes(self, input_dir: str, output_dir: str, source_palette: List[Tuple[int, int, int]], target_palette: List[Tuple[int, int, int]]) -> List[Dict]:
        os.makedirs(output_dir, exist_ok=True)

        image_files = [f for f in os.listdir(input_dir) if f.lower().endswith(('.png', '.jpg', '.jpeg'))]

        results = []

        for image_file in image_files:
            input_path = os.path.join(input_dir, image_file)
            output_path = os.path.join(output_dir, image_file)

            try:
                self.swap_palette(input_path, source_palette, target_palette, output_path)
                results.append({
                    'file': image_file,
                    'success': True,
                    'output_path': output_path
                })
            except Exception as e:
                results.append({
                    'file': image_file,
                    'success': False,
                    'error': str(e)
                })

        return results

    def swap_with_hue_shift(self, image_path: str, hue_shift: int, output_path: str = None) -> Image.Image:
        import colorsys

        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        result = arr.copy()
        height, width = arr.shape[:2]

        for y in range(height):
            for x in range(width):
                alpha = arr[y, x, 3]
                if alpha > 0:
                    r, g, b = arr[y, x, :3] / 255.0

                    h, s, v = colorsys.rgb_to_hsv(r, g, b)

                    h = (h + hue_shift / 360.0) % 1.0

                    r, g, b = colorsys.hsv_to_rgb(h, s, v)

                    result[y, x, :3] = (int(r * 255), int(g * 255), int(b * 255))

        result_img = Image.fromarray(result, mode='RGBA')

        if output_path:
            result_img.save(output_path)

        return result_img

    def get_palette_compatibility(self, image1_path: str, image2_path: str) -> float:
        palette1 = set(self.extract_palette_from_image(image1_path))
        palette2 = set(self.extract_palette_from_image(image2_path))

        if not palette1 or not palette2:
            return 0.0

        common_colors = len(palette1 & palette2)
        total_colors = len(palette1 | palette2)

        return common_colors / total_colors if total_colors > 0 else 0.0