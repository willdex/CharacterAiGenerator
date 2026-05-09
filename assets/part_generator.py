import os
import json
from PIL import Image, ImageDraw
import numpy as np
from typing import Dict, List, Optional


class SpritePartGenerator:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)
        self.assets_dir = self.config.get('assets_dir', 'assets')

    def generate_part(self, part_type: str, color: tuple, outline_color: tuple = (26, 26, 26)) -> Image.Image:
        img = Image.new('RGBA', (self.frame_width, self.frame_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        center_x = self.frame_width // 2
        center_y = self.frame_height // 2

        if part_type == 'head':
            draw.ellipse([center_x - 12, center_y - 14, center_x + 12, center_y + 6], fill=color, outline=outline_color, width=1)
            draw.ellipse([center_x - 8, center_y - 8, center_x - 4, center_y - 4], fill=(50, 50, 50, 255))
            draw.ellipse([center_x + 4, center_y - 8, center_x + 8, center_y - 4], fill=(50, 50, 50, 255))

        elif part_type == 'torso':
            draw.rectangle([center_x - 10, center_y - 8, center_x + 10, center_y + 16], fill=color, outline=outline_color, width=1)
            draw.line([center_x - 10, center_y, center_x + 10, center_y], fill=outline_color, width=1)

        elif part_type == 'legs':
            draw.rectangle([center_x - 8, center_y - 2, center_x - 2, center_y + 18], fill=color, outline=outline_color, width=1)
            draw.rectangle([center_x + 2, center_y - 2, center_x + 8, center_y + 18], fill=color, outline=outline_color, width=1)

        return img

    def generate_idle_frames(self, character_id: str, config: Dict, output_dir: str):
        primary = tuple(config.get('palette', {}).get('primary', [139, 90, 43]))[:3]
        outline = tuple(config.get('palette', {}).get('outline', [26, 26, 26]))[:3]

        os.makedirs(os.path.join(output_dir, 'idle'), exist_ok=True)

        for direction in ['front', 'left', 'right', 'back']:
            for frame_idx in range(4):
                frame = self.create_idle_frame(primary, outline, direction, frame_idx)
                frame_path = os.path.join(output_dir, 'idle', f'{character_id}_idle_{direction}_{frame_idx:02d}.png')
                frame.save(frame_path)

    def generate_walk_frames(self, character_id: str, config: Dict, output_dir: str):
        primary = tuple(config.get('palette', {}).get('primary', [139, 90, 43]))[:3]
        outline = tuple(config.get('palette', {}).get('outline', [26, 26, 26]))[:3]

        os.makedirs(os.path.join(output_dir, 'walk'), exist_ok=True)

        for direction in ['front', 'left', 'right', 'back']:
            for frame_idx in range(6):
                frame = self.create_walk_frame(primary, outline, direction, frame_idx)
                frame_path = os.path.join(output_dir, 'walk', f'{character_id}_walk_{direction}_{frame_idx:02d}.png')
                frame.save(frame_path)

    def create_idle_frame(self, body_color: tuple, outline: tuple, direction: str, frame_idx: int) -> Image.Image:
        img = Image.new('RGBA', (self.frame_width, self.frame_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        center_x = self.frame_width // 2
        center_y = self.frame_height // 2

        bob_offset = 0
        if frame_idx == 1 or frame_idx == 3:
            bob_offset = -1

        head_center_y = center_y - 12 + bob_offset
        torso_top = center_y - 8 + bob_offset
        torso_bottom = center_y + 8 + bob_offset
        legs_top = center_y + 6 + bob_offset
        legs_bottom = center_y + 22

        draw.ellipse([center_x - 10, head_center_y - 10, center_x + 10, head_center_y + 6], fill=body_color, outline=outline, width=1)

        if direction == 'left':
            draw.ellipse([center_x - 7, head_center_y - 5, center_x - 3, head_center_y - 1], fill=(50, 50, 50, 255))
        elif direction == 'right':
            draw.ellipse([center_x + 3, head_center_y - 5, center_x + 7, head_center_y - 1], fill=(50, 50, 50, 255))
        elif direction == 'front':
            draw.ellipse([center_x - 7, head_center_y - 5, center_x - 3, head_center_y - 1], fill=(50, 50, 50, 255))
            draw.ellipse([center_x + 3, head_center_y - 5, center_x + 7, head_center_y - 1], fill=(50, 50, 50, 255))
        else:
            pass

        draw.rectangle([center_x - 8, torso_top, center_x + 8, torso_bottom], fill=body_color, outline=outline, width=1)

        draw.line([center_x - 8, torso_top + 6, center_x + 8, torso_top + 6], fill=outline, width=1)

        draw.rectangle([center_x - 7, legs_top, center_x - 2, legs_bottom], fill=body_color, outline=outline, width=1)
        draw.rectangle([center_x + 2, legs_top, center_x + 7, legs_bottom], fill=body_color, outline=outline, width=1)

        return img

    def create_walk_frame(self, body_color: tuple, outline: tuple, direction: str, frame_idx: float) -> Image.Image:
        img = Image.new('RGBA', (self.frame_width, self.frame_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        center_x = self.frame_width // 2
        center_y = self.frame_height // 2

        walk_cycle = [
            (-2, 0, 1, 2),
            (0, 1, 0, 1),
            (2, 0, -1, -2),
            (0, -1, 0, -1)
        ]

        cycle_idx = int(frame_idx % 4)
        leg_swing_l, leg_swing_r, arm_swing_l, arm_swing_r = walk_cycle[cycle_idx]

        head_center_y = center_y - 12
        torso_top = center_y - 8
        torso_bottom = center_y + 8

        draw.ellipse([center_x - 10, head_center_y - 10, center_x + 10, head_center_y + 6], fill=body_color, outline=outline, width=1)

        if direction != 'back':
            eye_offset_x = -3 if direction == 'left' else (3 if direction == 'right' else 0)
            draw.ellipse([center_x + eye_offset_x - 3, head_center_y - 3, center_x + eye_offset_x, head_center_y], fill=(50, 50, 50, 255))
            if direction == 'front':
                draw.ellipse([center_x - 3, head_center_y - 3, center_x, head_center_y], fill=(50, 50, 50, 255))

        draw.rectangle([center_x - 8, torso_top, center_x + 8, torso_bottom], fill=body_color, outline=outline, width=1)

        draw.line([center_x - 8, torso_top + 6, center_x + 8, torso_top + 6], fill=outline, width=1)

        leg_offset_x = 2 if leg_swing_r > 0 else (-2 if leg_swing_l < 0 else 0)

        left_leg_top = torso_bottom
        left_leg_bottom = left_leg_top + 14 + leg_swing_l

        right_leg_top = torso_bottom
        right_leg_bottom = right_leg_top + 14 + leg_swing_r

        draw.rectangle([center_x - 7 + leg_offset_x, left_leg_top, center_x - 2 + leg_offset_x, left_leg_bottom], fill=body_color, outline=outline, width=1)
        draw.rectangle([center_x + 2 - leg_offset_x, right_leg_top, center_x + 7 - leg_offset_x, right_leg_bottom], fill=body_color, outline=outline, width=1)

        return img

    def generate_parts_for_character(self, character_id: str, config: Dict, output_dir: str):
        os.makedirs(output_dir, exist_ok=True)

        primary = tuple(config.get('palette', {}).get('primary', [139, 90, 43]))[:3]
        outline = tuple(config.get('palette', {}).get('outline', [26, 26, 26]))[:3]

        for part_name in ['head', 'torso', 'legs']:
            part_img = self.generate_part(part_name, primary, outline)
            part_path = os.path.join(output_dir, f'{character_id}_{part_name}.png')
            part_img.save(part_path)

        self.generate_idle_frames(character_id, config, output_dir)
        self.generate_walk_frames(character_id, config, output_dir)


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Sprite Part Generator')
    parser.add_argument('command', choices=['generate', 'list'], help='Command')
    parser.add_argument('--character', help='Character ID')
    parser.add_argument('--output', help='Output directory')

    args = parser.parse_args()

    generator = SpritePartGenerator()

    if args.command == 'generate':
        if not args.character:
            print("Error: --character required")
            return

        config_path = f'configs/characters/{args.character}.json'
        if not os.path.exists(config_path):
            print(f"Config not found: {config_path}")
            return

        with open(config_path, 'r') as f:
            config = json.load(f)

        output_dir = args.output or os.path.join('assets', 'parts', args.character)

        generator.generate_parts_for_character(args.character, config, output_dir)
        print(f"Generated parts for {args.character} in {output_dir}")

    elif args.command == 'list':
        for f in os.listdir('configs/characters'):
            if f.endswith('.json'):
                print(f.replace('.json', ''))


if __name__ == '__main__':
    main()