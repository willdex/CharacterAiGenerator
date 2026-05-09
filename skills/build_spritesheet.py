import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import json
import numpy as np


class BuildSpritesheetSkill:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.default_frame_width = self.config.get('frame_width', 64)
        self.default_frame_height = self.config.get('frame_height', 64)
        self.default_padding = self.config.get('padding', 0)

    def build_spritesheet(self, frames: List[str], output_path: str, layout: str = 'horizontal', metadata: Dict = None) -> Dict:
        if not frames:
            return {'error': 'No frames provided', 'success': False}

        valid_frames = [f for f in frames if os.path.exists(f)]

        if not valid_frames:
            return {'error': 'No valid frames found', 'success': False}

        first_img = Image.open(valid_frames[0])
        frame_width = metadata.get('frame_width', self.default_frame_width) if metadata else self.default_frame_width
        frame_height = metadata.get('frame_height', self.default_frame_height) if metadata else self.default_frame_height

        if layout == 'horizontal':
            spritesheet_width = len(valid_frames) * frame_width
            spritesheet_height = frame_height
        elif layout == 'vertical':
            spritesheet_width = frame_width
            spritesheet_height = len(valid_frames) * frame_height
        elif layout == 'grid':
            cols = metadata.get('columns', self.calculate_grid_columns(len(valid_frames))) if metadata else self.calculate_grid_columns(len(valid_frames))
            rows = (len(valid_frames) + cols - 1) // cols
            spritesheet_width = cols * frame_width
            spritesheet_height = rows * frame_height
        else:
            spritesheet_width = len(valid_frames) * frame_width
            spritesheet_height = frame_height

        spritesheet = Image.new('RGBA', (spritesheet_width, spritesheet_height), (0, 0, 0, 0))

        for i, frame_path in enumerate(valid_frames):
            img = Image.open(frame_path)

            if img.width != frame_width or img.height != frame_height:
                img = img.resize((frame_width, frame_height), Image.NEAREST)

            if layout == 'horizontal':
                x = i * frame_width
                y = 0
            elif layout == 'vertical':
                x = 0
                y = i * frame_height
            elif layout == 'grid':
                col = i % cols
                row = i // cols
                x = col * frame_width
                y = row * frame_height

            spritesheet.paste(img, (x, y), img)

        spritesheet.save(output_path)

        result = {
            'success': True,
            'output_path': output_path,
            'frame_count': len(valid_frames),
            'frame_width': frame_width,
            'frame_height': frame_height,
            'layout': layout,
            'dimensions': {
                'width': spritesheet_width,
                'height': spritesheet_height
            }
        }

        if metadata:
            result['metadata'] = metadata

        return result

    def calculate_grid_columns(self, frame_count: int) -> int:
        if frame_count <= 4:
            return 2
        elif frame_count <= 8:
            return 4
        elif frame_count <= 16:
            return 4
        else:
            return 8

    def extract_frames_from_spritesheet(self, spritesheet_path: str, frame_width: int, frame_height: int, output_dir: str, start_index: int = 0) -> List[str]:
        if not os.path.exists(spritesheet_path):
            return []

        spritesheet = Image.open(spritesheet_path)
        width = spritesheet.width
        height = spritesheet.height

        cols = width // frame_width
        rows = height // frame_height
        total_frames = cols * rows

        os.makedirs(output_dir, exist_ok=True)

        frames = []
        for idx in range(total_frames):
            col = idx % cols
            row = idx // cols

            x = col * frame_width
            y = row * frame_height

            frame = spritesheet.crop((x, y, x + frame_width, y + frame_height))

            output_path = os.path.join(output_dir, f'frame_{start_index + idx:03d}.png')
            frame.save(output_path)
            frames.append(output_path)

        return frames

    def build_animation_spritesheet(self, animations: Dict[str, List[str]], output_dir: str, metadata: Dict = None) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        all_frame_data = []
        animation_layout = {}
        current_x = 0

        max_height = 0

        for anim_name, frames in animations.items():
            valid_frames = [f for f in frames if os.path.exists(f)]
            if not valid_frames:
                continue

            frame_height = metadata.get('frame_height', self.default_frame_height) if metadata else self.default_frame_height
            frame_width = metadata.get('frame_width', self.default_frame_width) if metadata else self.default_frame_width

            animation_layout[anim_name] = {
                'x': current_x,
                'frame_count': len(valid_frames),
                'frame_width': frame_width
            }

            max_height = max(max_height, frame_height)
            current_x += len(valid_frames) * frame_width

            for i, frame_path in enumerate(valid_frames):
                all_frame_data.append({
                    'animation': anim_name,
                    'frame_index': i,
                    'source_path': frame_path
                })

        if not all_frame_data:
            return {'error': 'No valid frames in animations', 'success': False}

        spritesheet_width = current_x
        spritesheet_height = max_height

        spritesheet = Image.new('RGBA', (spritesheet_width, spritesheet_height), (0, 0, 0, 0))

        current_x = 0
        frame_index = 0

        for anim_name, frames in animations.items():
            valid_frames = [f for f in frames if os.path.exists(f)]
            if not valid_frames:
                continue

            frame_width = metadata.get('frame_width', self.default_frame_width) if metadata else self.default_frame_width

            for i, frame_path in enumerate(valid_frames):
                img = Image.open(frame_path)
                spritesheet.paste(img, (current_x + i * frame_width, 0), img)
                frame_index += 1

            current_x += len(valid_frames) * frame_width

        spritesheet_path = os.path.join(output_dir, 'animations_spritesheet.png')
        spritesheet.save(spritesheet_path)

        result = {
            'success': True,
            'spritesheet_path': spritesheet_path,
            'animations': animation_layout,
            'total_frames': len(all_frame_data),
            'dimensions': {
                'width': spritesheet_width,
                'height': spritesheet_height
            }
        }

        metadata_path = os.path.join(output_dir, 'spritesheet_metadata.json')
        with open(metadata_path, 'w') as f:
            json.dump(result, f, indent=2)

        return result

    def create_character_spritesheet(self, character_data: Dict, output_path: str) -> Dict:
        parts = character_data.get('parts', {})

        frame_width = character_data.get('frame_width', self.default_frame_width)
        frame_height = character_data.get('frame_height', self.default_frame_height)

        spritesheet_width = frame_width * 4
        spritesheet_height = frame_height * 4

        spritesheet = Image.new('RGBA', (spritesheet_width, spritesheet_height), (0, 0, 0, 0))

        directions = ['front', 'left', 'right', 'back']
        animations = ['idle', 'walk', 'attack', 'special']

        frame_idx = 0
        for anim_idx, anim in enumerate(animations):
            for dir_idx, direction in enumerate(directions):
                part = parts.get(direction, {})

                if isinstance(part, dict) and 'layers' in part:
                    combined = self.combine_layers(part['layers'], frame_width, frame_height)
                else:
                    combined = self.create_blank_frame(frame_width, frame_height)

                x = dir_idx * frame_width
                y = anim_idx * frame_height

                spritesheet.paste(combined, (x, y), combined)
                frame_idx += 1

        spritesheet.save(output_path)

        return {
            'success': True,
            'output_path': output_path,
            'frame_width': frame_width,
            'frame_height': frame_height,
            'directions': directions,
            'animations': animations,
            'total_frames': frame_idx,
            'dimensions': {
                'width': spritesheet_width,
                'height': spritesheet_height
            }
        }

    def combine_layers(self, layers: List[Image.Image], width: int, height: int) -> Image.Image:
        result = Image.new('RGBA', (width, height), (0, 0, 0, 0))

        for layer in layers:
            if layer.width != width or layer.height != height:
                layer = layer.resize((width, height), Image.NEAREST)
            result = Image.alpha_composite(result, layer)

        return result

    def create_blank_frame(self, width: int, height: int) -> Image.Image:
        return Image.new('RGBA', (width, height), (0, 0, 0, 0))

    def get_spritesheet_info(self, spritesheet_path: str) -> Dict:
        if not os.path.exists(spritesheet_path):
            return {'error': 'Spritesheet not found'}

        img = Image.open(spritesheet_path)

        info = {
            'path': spritesheet_path,
            'width': img.width,
            'height': img.height,
            'format': img.format,
            'mode': img.mode
        }

        metadata_path = spritesheet_path.replace('.png', '_metadata.json')
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                info['metadata'] = json.load(f)

        return info

    def split_by_direction(self, spritesheet_path: str, frame_width: int, frame_height: int, directions: List[str], output_dir: str) -> Dict:
        if not os.path.exists(spritesheet_path):
            return {'error': 'Spritesheet not found'}

        spritesheet = Image.open(spritesheet_path)
        total_width_frames = spritesheet.width // frame_width
        total_height_frames = spritesheet.height // frame_height
        total_frames = total_width_frames * total_height_frames

        frames_per_direction = total_frames // len(directions) if directions else total_frames

        os.makedirs(output_dir, exist_ok=True)

        direction_frames = {}

        for dir_idx, direction in enumerate(directions):
            dir_frames = []
            start_frame = dir_idx * frames_per_direction

            for i in range(frames_per_direction):
                frame_idx = start_frame + i
                col = frame_idx % total_width_frames
                row = frame_idx // total_width_frames

                x = col * frame_width
                y = row * frame_height

                frame = spritesheet.crop((x, y, x + frame_width, y + frame_height))

                output_path = os.path.join(output_dir, f'{direction}_frame_{i:02d}.png')
                frame.save(output_path)
                dir_frames.append(output_path)

            direction_frames[direction] = dir_frames

        return {
            'success': True,
            'direction_frames': direction_frames,
            'frames_per_direction': frames_per_direction
        }