import os
import json
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np


class CharacterBuilderSkill:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.default_frame_width = self.config.get('frame_width', 64)
        self.default_frame_height = self.config.get('frame_height', 64)
        self.assets_dir = self.config.get('assets_dir', 'assets')

    def build_character(self, character_spec: Dict, output_dir: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        character_id = character_spec.get('id', 'character')
        frame_width = character_spec.get('frame_width', self.default_frame_width)
        frame_height = character_spec.get('frame_height', self.default_frame_height)

        animations = character_spec.get('animations', {})
        directions = character_spec.get('directions', ['front', 'left', 'right', 'back'])

        all_frames = {}

        for anim_name, anim_config in animations.items():
            all_frames[anim_name] = {}

            for direction in directions:
                if direction in anim_config:
                    layers = anim_config[direction].get('layers', [])

                    combined = self.combine_layers_from_paths(layers, frame_width, frame_height)

                    output_path = os.path.join(output_dir, f'{character_id}_{anim_name}_{direction}.png')
                    combined.save(output_path)

                    all_frames[anim_name][direction] = output_path
                else:
                    default_frame = self.create_default_frame(frame_width, frame_height)
                    output_path = os.path.join(output_dir, f'{character_id}_{anim_name}_{direction}.png')
                    default_frame.save(output_path)
                    all_frames[anim_name][direction] = output_path

        metadata = {
            'id': character_id,
            'frame_width': frame_width,
            'frame_height': frame_height,
            'animations': list(animations.keys()),
            'directions': directions,
            'frames': all_frames
        }

        metadata_path = os.path.join(output_dir, f'{character_id}_metadata.json')
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        return {
            'success': True,
            'character_id': character_id,
            'output_dir': output_dir,
            'animations': all_frames,
            'metadata': metadata
        }

    def combine_layers_from_paths(self, layers: List[Dict], width: int, height: int) -> Image.Image:
        result = Image.new('RGBA', (width, height), (0, 0, 0, 0))

        for layer_spec in layers:
            layer_path = layer_spec.get('path')
            offset = layer_spec.get('offset', (0, 0))

            if layer_path and os.path.exists(layer_path):
                layer = Image.open(layer_path).convert('RGBA')

                if layer.width != width or layer.height != height:
                    layer = layer.resize((width, height), Image.NEAREST)

                offset_x, offset_y = offset
                offset_x = max(0, min(offset_x, width - layer.width))
                offset_y = max(0, min(offset_y, height - layer.height))

                result = Image.alpha_composite(result, layer)

        return result

    def create_default_frame(self, width: int, height: int) -> Image.Image:
        return Image.new('RGBA', (width, height), (0, 0, 0, 0))

    def assemble_from_parts(self, parts: Dict[str, Dict], animation_config: Dict, output_dir: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        frame_width = self.default_frame_width
        frame_height = self.default_frame_height

        animations = {}

        for anim_name, anim_frames in animation_config.items():
            animations[anim_name] = {}
            frames_this_anim = []

            for frame_data in anim_frames:
                frame = Image.new('RGBA', (frame_width, frame_height), (0, 0, 0, 0))

                for part_name, part_config in frame_data.items():
                    if part_name in parts:
                        part_path = parts[part_name].get('path')
                        offset = part_config.get('offset', (0, 0))

                        if part_path and os.path.exists(part_path):
                            part_img = Image.open(part_path).convert('RGBA')
                            frame = self.paste_on_frame(frame, part_img, offset)

                frame_path = os.path.join(output_dir, f'{anim_name}_{len(frames_this_anim):03d}.png')
                frame.save(frame_path)
                frames_this_anim.append(frame_path)

            animations[anim_name] = frames_this_anim

        return {
            'success': True,
            'animations': animations,
            'output_dir': output_dir
        }

    def paste_on_frame(self, frame: Image.Image, part: Image.Image, offset: Tuple[int, int]) -> Image.Image:
        offset_x, offset_y = offset

        frame_x = max(0, min(offset_x, frame.width - part.width))
        frame_y = max(0, min(offset_y, frame.height - part.height))

        temp = Image.new('RGBA', frame.size, (0, 0, 0, 0))
        temp.paste(part, (frame_x, frame_y), part)

        return Image.alpha_composite(frame, temp)

    def validate_character_spec(self, character_spec: Dict) -> Tuple[bool, List[str]]:
        errors = []

        required_fields = ['id', 'animations']
        for field in required_fields:
            if field not in character_spec:
                errors.append(f"Missing required field: {field}")

        if 'animations' in character_spec:
            animations = character_spec['animations']
            if not animations:
                errors.append("At least one animation is required")

            for anim_name, anim_config in animations.items():
                if not isinstance(anim_config, dict):
                    errors.append(f"Animation '{anim_name}' must be a dict")
                    continue

                directions = anim_config.get('directions', ['front', 'left', 'right', 'back'])
                if not all(isinstance(d, str) for d in directions):
                    errors.append(f"Directions for '{anim_name}' must be strings")

        return len(errors) == 0, errors

    def add_animation_to_character(self, existing_metadata_path: str, new_animation: Dict, output_dir: str) -> Dict:
        if not os.path.exists(existing_metadata_path):
            return {'error': 'Character metadata not found', 'success': False}

        with open(existing_metadata_path, 'r') as f:
            metadata = json.load(f)

        character_id = metadata.get('id', 'character')
        frame_width = metadata.get('frame_width', self.default_frame_width)
        frame_height = metadata.get('frame_height', self.default_frame_height)

        new_anim_name = new_animation.get('name')
        new_frames = {}

        directions = new_animation.get('directions', ['front', 'left', 'right', 'back'])
        frames_data = new_animation.get('frames', [])

        for i, frame_data in enumerate(frames_data):
            for direction in directions:
                if direction in frame_data:
                    layer_path = frame_data[direction].get('path')

                    if layer_path and os.path.exists(layer_path):
                        layer = Image.open(layer_path).convert('RGBA')
                        if layer.width != frame_width or layer.height != frame_height:
                            layer = layer.resize((frame_width, frame_height), Image.NEAREST)

                        output_path = os.path.join(output_dir, f'{character_id}_{new_anim_name}_{direction}_{i:03d}.png')
                        layer.save(output_path)

                        if new_anim_name not in new_frames:
                            new_frames[new_anim_name] = {}
                        if direction not in new_frames[new_anim_name]:
                            new_frames[new_anim_name][direction] = []
                        new_frames[new_anim_name][direction].append(output_path)

        os.makedirs(output_dir, exist_ok=True)

        for anim_name, anim_frames in new_frames.items():
            for direction, frames in anim_frames.items():
                for i, frame_path in enumerate(frames):
                    pass

        metadata['animations'].append(new_anim_name)

        updated_metadata_path = os.path.join(output_dir, f'{character_id}_metadata.json')
        with open(updated_metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        return {
            'success': True,
            'new_animation': new_anim_name,
            'frames': new_frames,
            'metadata_path': updated_metadata_path
        }

    def generate_character_variants(self, base_character_spec: Dict, variants: List[Dict], output_dir: str) -> List[Dict]:
        results = []

        for i, variant_spec in enumerate(variants):
            variant_id = variant_spec.get('id', f"{base_character_spec['id']}_var{i}")
            variant_spec['id'] = variant_id

            variant_spec['animations'] = base_character_spec.get('animations', {})

            for anim_name, anim_config in variant_spec.get('animations', {}).items():
                for direction in anim_config:
                    if 'palette_swap' in variant_spec:
                        pass

            result = self.build_character(variant_spec, os.path.join(output_dir, variant_id))
            results.append(result)

        return results

    def create_sprite_sheet_from_character(self, character_metadata_path: str, output_path: str, layout: str = 'horizontal') -> Dict:
        if not os.path.exists(character_metadata_path):
            return {'error': 'Character metadata not found', 'success': False}

        with open(character_metadata_path, 'r') as f:
            metadata = json.load(f)

        all_frames = []
        frame_width = metadata.get('frame_width', 64)
        frame_height = metadata.get('frame_height', 64)

        for anim_name, anim_data in metadata.get('frames', {}).items():
            for direction, frame_path in anim_data.items():
                if os.path.exists(frame_path):
                    all_frames.append(frame_path)

        if not all_frames:
            return {'error': 'No valid frames found', 'success': False}

        if layout == 'horizontal':
            sheet_width = len(all_frames) * frame_width
            sheet_height = frame_height
        elif layout == 'vertical':
            sheet_width = frame_width
            sheet_height = len(all_frames) * frame_height
        else:
            return {'error': f'Unknown layout: {layout}', 'success': False}

        spritesheet = Image.new('RGBA', (sheet_width, sheet_height), (0, 0, 0, 0))

        for i, frame_path in enumerate(all_frames):
            img = Image.open(frame_path)

            if layout == 'horizontal':
                x = i * frame_width
                y = 0
            else:
                x = 0
                y = i * frame_height

            spritesheet.paste(img, (x, y), img)

        spritesheet.save(output_path)

        return {
            'success': True,
            'output_path': output_path,
            'frame_count': len(all_frames),
            'layout': layout
        }

    def extract_parts_from_character(self, character_frames_dir: str, parts_dir: str) -> Dict:
        os.makedirs(parts_dir, exist_ok=True)

        frame_files = [f for f in os.listdir(character_frames_dir) if f.endswith('.png')]

        parts = {
            'heads': [],
            'torsos': [],
            'legs': [],
            'weapons': [],
            'accessories': []
        }

        for frame_file in frame_files:
            frame_path = os.path.join(character_frames_dir, frame_file)

            if '_head_' in frame_file.lower():
                parts['heads'].append(frame_path)
            elif '_torso_' in frame_file.lower():
                parts['torsos'].append(frame_path)
            elif '_legs_' in frame_file.lower():
                parts['legs'].append(frame_path)
            elif '_weapon_' in frame_file.lower():
                parts['weapons'].append(frame_path)
            elif '_acc_' in frame_file.lower():
                parts['accessories'].append(frame_path)

        return parts