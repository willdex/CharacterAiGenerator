import os
import json
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageDraw
import numpy as np


class PartLayer:
    def __init__(self, image: Image.Image, pivot: Tuple[int, int], offset: Tuple[int, int] = (0, 0), flip_h: bool = False, tint: Tuple[int, int, int, int] = (255, 255, 255, 255)):
        self.image = image
        self.pivot = pivot
        self.offset = offset
        self.flip_h = flip_h
        self.tint = tint

    def render(self, canvas: Image.Image, base_pos: Tuple[int, int]):
        if self.flip_h:
            render_img = self.image.transpose(Image.FLIP_LEFT_RIGHT)
        else:
            render_img = self.image

        if self.tint != (255, 255, 255, 255):
            render_img = self.apply_tint(render_img)

        x = base_pos[0] + self.offset[0] - self.pivot[0]
        y = base_pos[1] + self.offset[1] - self.pivot[1]

        if x + render_img.width < 0 or y + render_img.height < 0:
            return
        if x > canvas.width or y > canvas.height:
            return

        canvas.paste(render_img, (int(x), int(y)), render_img)

    def apply_tint(self, img: Image.Image) -> Image.Image:
        arr = np.array(img)
        r, g, b, a = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2], arr[:, :, 3]

        tint_r, tint_g, tint_b, tint_a = self.tint

        arr[:, :, 0] = np.clip(arr[:, :, 0] * tint_r // 255, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * tint_g // 255, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * tint_b // 255, 0, 255)

        return Image.fromarray(arr, mode='RGBA')


class CharacterAssembler:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.resolution = self.config.get('resolution', 512)
        self.parts_dir = self.config.get('parts_dir', 'assets/master_character')
        self.output_dir = self.config.get('output_dir', 'output/assembled')
        self.default_palette = self.config.get('default_palette', 'default')

    def load_part_variants(self, character_id: str, part_name: str) -> List[Dict]:
        part_dir = os.path.join(self.parts_dir, character_id, part_name)
        if not os.path.exists(part_dir):
            return []

        variants = []
        for f in os.listdir(part_dir):
            if not f.endswith('.png'):
                continue

            if f == 'metadata.json':
                continue

            part_path = os.path.join(part_dir, f)
            variant_name = f.replace('.png', '')

            metadata_path = os.path.join(part_dir, 'metadata.json')
            pivot = [self.resolution // 2, self.resolution // 2]
            if os.path.exists(metadata_path):
                with open(metadata_path, 'r') as mf:
                    metadata = json.load(mf)
                    pivot = metadata.get('pivot', pivot)

            variants.append({
                'name': variant_name,
                'path': part_path,
                'pivot': tuple(pivot)
            })

        return variants

    def load_character_config(self, character_id: str) -> Optional[Dict]:
        config_path = os.path.join('configs', 'characters', f'{character_id}.json')
        if not os.path.exists(config_path):
            return None

        with open(config_path, 'r') as f:
            return json.load(f)

    def assemble_character(self, character_id: str, variant: str = 'default', palette_name: str = None) -> Tuple[bool, str]:
        config = self.load_character_config(character_id)
        if not config:
            return False, f"Character config not found: {character_id}"

        layers = self.build_layer_stack(character_id, variant, config, palette_name)

        if not layers:
            return False, f"No parts found for character: {character_id}"

        canvas = Image.new('RGBA', (self.resolution, self.resolution), (0, 0, 0, 0))

        base_pos = (self.resolution // 2, self.resolution // 2)

        for layer in layers:
            layer.render(canvas, base_pos)

        os.makedirs(self.output_dir, exist_ok=True)
        output_path = os.path.join(self.output_dir, f'{character_id}_{variant}.png')
        canvas.save(output_path)

        return True, output_path

    def build_layer_stack(self, character_id: str, variant: str, config: Dict, palette_name: str = None) -> List[PartLayer]:
        layers = []

        part_order = [
            'cloaks', 'boots', 'leg_left', 'leg_right', 'thigh_left', 'thigh_right',
            'torso', 'belt', 'upper_arm_left', 'upper_arm_right', 'lower_arm_left',
            'lower_arm_right', 'hand_left', 'hand_right', 'head', 'hair', 'beard', 'accessories'
        ]

        palettes = config.get('palettes', {})
        current_palette = palettes.get(palette_name or self.default_palette, palettes.get('default', {}))

        for part_name in part_order:
            part_variants = self.load_part_variants(character_id, part_name)
            if not part_variants:
                continue

            selected_variant = self.select_variant(part_variants, variant, part_name)

            if not selected_variant:
                continue

            try:
                img = Image.open(selected_variant['path']).convert('RGBA')

                if img.width != self.resolution or img.height != self.resolution:
                    img = img.resize((self.resolution, self.resolution), Image.LANCZOS)

                tint = self.get_part_tint(part_name, current_palette)

                layer = PartLayer(
                    image=img,
                    pivot=selected_variant['pivot'],
                    offset=(0, 0),
                    flip_h=False,
                    tint=tint
                )

                layers.append(layer)

            except Exception as e:
                print(f"Error loading part {part_name}: {e}")
                continue

        return layers

    def select_variant(self, variants: List[Dict], variant: str, part_name: str) -> Optional[Dict]:
        if not variants:
            return None

        variant_name_map = {
            'default': 'default',
            'armor': 'armor',
            'cloth': 'cloth',
            'naked': 'naked'
        }

        target = variant_name_map.get(variant, 'default')

        for v in variants:
            if target in v['name'].lower():
                return v

        return variants[0]

    def get_part_tint(self, part_name: str, palette: Dict) -> Tuple[int, int, int, int]:
        tint_map = {
            'hair': palette.get('hair', [255, 255, 255, 255]),
            'skin': palette.get('skin', [255, 220, 177, 255]),
            'torso': palette.get('torso', [139, 90, 43, 255]),
            'legs': palette.get('legs', [92, 64, 51, 255]),
            'boots': palette.get('boots', [101, 67, 33, 255]),
            'cloak': palette.get('cloak', [139, 0, 0, 255]),
            'armor': palette.get('armor', [128, 128, 128, 255])
        }

        tint = tint_map.get(part_name, [255, 255, 255, 255])

        if isinstance(tint, list):
            return tuple(tint)
        return tint

    def generate_variants(self, character_id: str) -> Dict:
        variants = []

        for variant_name in ['default', 'armor', 'cloth', 'naked']:
            for palette_name in ['default', 'dark', 'light', 'red', 'blue']:
                success, result = self.assemble_character(character_id, variant_name, palette_name)
                if success:
                    variants.append({
                        'variant': variant_name,
                        'palette': palette_name,
                        'path': result
                    })

        return {
            'character_id': character_id,
            'total_variants': len(variants),
            'variants': variants
        }

    def create_sprite_sheet(self, character_id: str, output_path: str, cols: int = 4) -> bool:
        variants = []

        for variant_name in ['default', 'armor', 'cloth']:
            success, result = self.assemble_character(character_id, variant_name)
            if success:
                variants.append(result)

        if not variants:
            return False

        cell_width = self.resolution
        cell_height = self.resolution
        rows = (len(variants) + cols - 1) // cols

        sheet_width = cols * cell_width
        sheet_height = rows * cell_height

        sheet = Image.new('RGBA', (sheet_width, sheet_height), (0, 0, 0, 0))

        for i, variant_path in enumerate(variants):
            img = Image.open(variant_path).convert('RGBA')
            row = i // cols
            col = i % cols
            x = col * cell_width
            y = row * cell_height
            sheet.paste(img, (x, y), img)

        sheet.save(output_path)
        return True


class PaletteSwapSystem:
    def __init__(self, config: Dict = None):
        self.config = config or {}

    def create_palette_mapping(self, source_colors: List[Tuple[int, int, int]], target_colors: List[Tuple[int, int, int]]) -> Dict:
        mapping = {}

        for src_color in source_colors:
            nearest_target = self.find_nearest_color(src_color, target_colors)
            mapping[src_color] = nearest_target

        return mapping

    def find_nearest_color(self, color: Tuple[int, int, int], palette: List[Tuple[int, int, int]]) -> Tuple[int, int, int]:
        if not palette:
            return color

        min_dist = float('inf')
        nearest = palette[0]

        for p in palette:
            dist = self.color_distance(color, p)
            if dist < min_dist:
                min_dist = dist
                nearest = p

        return nearest

    def color_distance(self, c1: Tuple[int, int, int], c2: Tuple[int, int, int]) -> float:
        return np.sqrt(sum((a - b) ** 2 for a, b in zip(c1, c2)))

    def swap_palette_on_image(self, image_path: str, palette_mapping: Dict, output_path: str = None) -> Image.Image:
        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        result = arr.copy()

        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if arr[y, x, 3] > 0:
                    original = tuple(arr[y, x, :3])
                    if original in palette_mapping:
                        result[y, x, :3] = palette_mapping[original]

        result_img = Image.fromarray(result, mode='RGBA')

        if output_path:
            result_img.save(output_path)

        return result_img


class CharacterVariationBuilder:
    def __init__(self, config: Dict = None):
        self.config = config or {}

    def build_variation_config(self, base_character_id: str, variation_type: str, params: Dict) -> Dict:
        base_path = os.path.join('configs', 'characters', f'{base_character_id}.json')

        if not os.path.exists(base_path):
            return {'error': 'Base character not found'}

        with open(base_path, 'r') as f:
            base = json.load(f)

        variation_id = f"{base_character_id}_{variation_type}"

        variation = {
            'character': variation_id,
            'base_character': base_character_id,
            'variation_type': variation_type,
            'style': base.get('style', 'generic'),
            'palette': params.get('palette', base.get('palette', {})),
            'animations': base.get('animations', {}),
            'parts': params.get('parts', base.get('parts', {})),
            'description': f"{variation_type} variant of {base_character_id}"
        }

        return variation

    def save_variation(self, variation: Dict) -> bool:
        variation_id = variation.get('character')
        if not variation_id:
            return False

        os.makedirs('configs/characters', exist_ok=True)
        config_path = os.path.join('configs', 'characters', f'{variation_id}.json')

        try:
            with open(config_path, 'w') as f:
                json.dump(variation, f, indent=4)
            return True
        except Exception as e:
            print(f"Error saving variation: {e}")
            return False


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Character Assembler')
    parser.add_argument('command', choices=['assemble', 'variants', 'sheet'], help='Command')
    parser.add_argument('--character', help='Character ID')
    parser.add_argument('--variant', default='default', help='Variant name')
    parser.add_argument('--palette', help='Palette name')
    parser.add_argument('--output', help='Output path')

    args = parser.parse_args()

    assembler = CharacterAssembler()

    if args.command == 'assemble':
        if not args.character:
            print("Error: --character required")
            return
        success, result = assembler.assemble_character(args.character, args.variant, args.palette)
        print(json.dumps({'success': success, 'path': result}, indent=2))

    elif args.command == 'variants':
        if not args.character:
            print("Error: --character required")
            return
        result = assembler.generate_variants(args.character)
        print(json.dumps(result, indent=2))

    elif args.command == 'sheet':
        if not args.character:
            print("Error: --character required")
            return
        output = args.output or f'output/{args.character}_spritesheet.png'
        success = assembler.create_sprite_sheet(args.character, output)
        print(json.dumps({'success': success, 'path': output}, indent=2))


if __name__ == '__main__':
    main()