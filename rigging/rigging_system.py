import os
import json
from typing import Dict, List, Optional, Tuple
from PIL import Image
import numpy as np


class PartMetadata:
    def __init__(self, data: Dict = None):
        self.data = data or {}
        self.part_name = self.data.get('part', '')
        self.pivot = tuple(self.data.get('pivot', [0, 0]))
        self.attach_to = self.data.get('attach_to', None)
        self.layer = self.data.get('layer', 0)
        self.bone_name = self.data.get('bone_name', None)
        self.ik_enabled = self.data.get('ik_enabled', False)
        self.flip_h = self.data.get('flip_horizontal', False)
        self.color_tint = self.data.get('color_tint', [255, 255, 255, 255])
        self.variant_group = self.data.get('variant_group', None)
        self.required = self.data.get('required', True)

    def to_dict(self) -> Dict:
        return {
            'part': self.part_name,
            'pivot': list(self.pivot),
            'attach_to': self.attach_to,
            'layer': self.layer,
            'bone_name': self.bone_name,
            'ik_enabled': self.ik_enabled,
            'flip_horizontal': self.flip_h,
            'color_tint': self.color_tint,
            'variant_group': self.variant_group,
            'required': self.required
        }

    def save(self, path: str):
        with open(path, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)

    @classmethod
    def load(cls, path: str) -> 'PartMetadata':
        with open(path, 'r') as f:
            return cls(json.load(f))


class RiggingSystem:
    DEFAULT_LAYER_ORDER = [
        'background',
        'cloaks',
        'boots',
        'leg_left',
        'leg_right',
        'thigh_left',
        'thigh_right',
        'torso',
        'belt',
        'upper_arm_left',
        'upper_arm_right',
        'lower_arm_left',
        'lower_arm_right',
        'hand_left',
        'hand_right',
        'head',
        'hair',
        'beard',
        'accessories',
        'foreground'
    ]

    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.master_resolution = self.config.get('master_resolution', 2048)
        self.target_resolution = self.config.get('target_resolution', 512)
        self.parts_dir = self.config.get('parts_dir', 'assets/master_character')
        self.output_dir = self.config.get('output_dir', 'output/rigged')
        self.bone_scale = self.config.get('bone_scale', 1.0)

    def create_part_structure(self, character_id: str) -> str:
        char_dir = os.path.join(self.parts_dir, character_id)
        os.makedirs(char_dir, exist_ok=True)

        for part_name in self.DEFAULT_LAYER_ORDER:
            part_dir = os.path.join(char_dir, part_name)
            os.makedirs(part_dir, exist_ok=True)

            metadata = PartMetadata({
                'part': part_name,
                'pivot': [self.target_resolution // 2, self.target_resolution // 2],
                'attach_to': self.get_parent_part(part_name),
                'layer': self.DEFAULT_LAYER_ORDER.index(part_name),
                'required': part_name in ['torso', 'head', 'leg_left', 'leg_right']
            })

            metadata.save(os.path.join(part_dir, 'metadata.json'))

        return char_dir

    def get_parent_part(self, part_name: str) -> Optional[str]:
        parent_map = {
            'head': 'torso',
            'hair': 'head',
            'beard': 'head',
            'upper_arm_left': 'torso',
            'upper_arm_right': 'torso',
            'lower_arm_left': 'upper_arm_left',
            'lower_arm_right': 'upper_arm_right',
            'hand_left': 'lower_arm_left',
            'hand_right': 'lower_arm_right',
            'thigh_left': 'torso',
            'thigh_right': 'torso',
            'leg_left': 'thigh_left',
            'leg_right': 'thigh_right',
            'foot_left': 'leg_left',
            'foot_right': 'leg_right',
            'belt': 'torso',
            'cloaks': 'torso',
            'boots': 'foot_left',
            'accessories': 'head'
        }
        return parent_map.get(part_name)

    def generate_skeleton_data(self, character_id: str) -> Dict:
        bones = []

        root_bone = {
            'name': 'root',
            'parent': None,
            'position': [self.target_resolution // 2, self.target_resolution // 2],
            'length': 0
        }
        bones.append(root_bone)

        body_bones = [
            {'name': 'torso', 'parent': 'root', 'length': 100},
            {'name': 'head', 'parent': 'torso', 'length': 60},
            {'name': 'upper_arm_left', 'parent': 'torso', 'length': 50},
            {'name': 'upper_arm_right', 'parent': 'torso', 'length': 50},
            {'name': 'lower_arm_left', 'parent': 'upper_arm_left', 'length': 45},
            {'name': 'lower_arm_right', 'parent': 'upper_arm_right', 'length': 45},
            {'name': 'hand_left', 'parent': 'lower_arm_left', 'length': 20},
            {'name': 'hand_right', 'parent': 'lower_arm_right', 'length': 20},
            {'name': 'thigh_left', 'parent': 'torso', 'length': 70},
            {'name': 'thigh_right', 'parent': 'torso', 'length': 70},
            {'name': 'leg_left', 'parent': 'thigh_left', 'length': 65},
            {'name': 'leg_right', 'parent': 'thigh_right', 'length': 65},
            {'name': 'foot_left', 'parent': 'leg_left', 'length': 25},
            {'name': 'foot_right', 'parent': 'leg_right', 'length': 25}
        ]

        for bone in body_bones:
            bone_data = {
                'name': bone['name'],
                'parent': bone['parent'],
                'position': [0, 0],
                'length': bone['length'] * self.bone_scale
            }
            bones.append(bone_data)

        return {
            'character_id': character_id,
            'bones': bones,
            'root_bone': 'root'
        }

    def generate_unity_rig_script(self, character_id: str, skeleton_data: Dict) -> str:
        bones = skeleton_data['bones']

        sb = []
        sb.append(f"using UnityEngine;\nusing UnityEngine.Experimental.U2D.Animation;\n\n")
        sb.append(f"public class {character_id}Skeleton : MonoBehaviour\n{{")

        for bone in bones:
            if bone['parent'] is None:
                continue
            sb.append(f"    public Transform {bone['name']};")

        sb.append(f"\n    void Start()\n    {{")
        sb.append(f"        InitializeBones();")
        sb.append(f"    }}\n")

        sb.append(f"    void InitializeBones()\n    {{")
        sb.append(f"        // Bone initialization done by Unity's SpriteSkin")
        sb.append(f"    }}\n")
        sb.append(f"}}")

        return '\n'.join(sb)


class PartValidator:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.min_resolution = self.config.get('min_resolution', 256)
        self.max_resolution = self.config.get('max_resolution', 4096)
        self.required_aspect_ratio = self.config.get('aspect_ratio', 1.0)

    def validate_part(self, part_path: str) -> Tuple[bool, List[str]]:
        errors = []

        if not os.path.exists(part_path):
            return False, [f"Part file not found: {part_path}"]

        try:
            img = Image.open(part_path)
            arr = np.array(img)

            if img.width < self.min_resolution or img.height < self.min_resolution:
                errors.append(f"Resolution too low: {img.width}x{img.height}")

            if img.width > self.max_resolution or img.height > self.max_resolution:
                errors.append(f"Resolution too high: {img.width}x{img.height}")

            aspect = img.width / img.height if img.height > 0 else 0
            if abs(aspect - self.required_aspect_ratio) > 0.1:
                errors.append(f"Bad aspect ratio: {aspect:.2f}")

            if arr.shape[2] < 4:
                errors.append("No alpha channel")

            if not self.has_visible_pixels(arr):
                errors.append("No visible pixels")

        except Exception as e:
            return False, [f"Error loading image: {str(e)}"]

        return len(errors) == 0, errors

    def has_visible_pixels(self, arr: np.ndarray) -> bool:
        if arr.shape[2] >= 4:
            return np.any(arr[:, :, 3] > 0)
        return np.any(arr[:, :, :3] > 0)

    def validate_character_directory(self, char_dir: str) -> Dict:
        required_parts = ['torso', 'head']
        optional_parts = ['hair', 'beard', 'upper_arm_left', 'upper_arm_right', 'belt', 'cloaks']

        results = {
            'valid': True,
            'parts': {},
            'missing_required': [],
            'warnings': []
        }

        if not os.path.exists(char_dir):
            return {'valid': False, 'error': f"Directory not found: {char_dir}"}

        for part_name in os.listdir(char_dir):
            part_dir = os.path.join(char_dir, part_name)
            if not os.path.isdir(part_dir):
                continue

            metadata_path = os.path.join(part_dir, 'metadata.json')
            if not os.path.exists(metadata_path):
                results['warnings'].append(f"Missing metadata for part: {part_name}")

            png_files = [f for f in os.listdir(part_dir) if f.endswith('.png')]
            if not png_files:
                if part_name in required_parts:
                    results['missing_required'].append(part_name)
                    results['valid'] = False
                continue

            for png_file in png_files:
                png_path = os.path.join(part_dir, png_file)
                valid, errors = self.validate_part(png_path)
                results['parts'][png_path] = {'valid': valid, 'errors': errors}
                if not valid:
                    results['valid'] = False

        return results


class PivotEditor:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.resolution = self.config.get('resolution', 512)

    def calculate_optimal_pivot(self, image_path: str) -> Tuple[int, int]:
        if not os.path.exists(image_path):
            return self.resolution // 2, self.resolution // 2

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        if not np.any(mask):
            return self.resolution // 2, self.resolution // 2

        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        pivot_x = (x_min + x_max) // 2
        pivot_y = y_min

        return int(pivot_x), int(pivot_y)

    def calculate_solid_center(self, image_path: str) -> Tuple[int, int]:
        if not os.path.exists(image_path):
            return self.resolution // 2, self.resolution // 2

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        if not np.any(mask):
            return self.resolution // 2, self.resolution // 2

        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        pivot_x = (x_min + x_max) // 2
        pivot_y = (y_min + y_max) // 2

        return int(pivot_x), int(pivot_y)

    def update_part_pivot(self, part_dir: str, pivot_x: int, pivot_y: int):
        metadata_path = os.path.join(part_dir, 'metadata.json')

        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                data = json.load(f)
        else:
            data = {}

        data['pivot'] = [pivot_x, pivot_y]

        with open(metadata_path, 'w') as f:
            json.dump(data, f, indent=2)

    def auto_set_pivots(self, character_dir: str) -> Dict:
        results = {}

        for part_name in os.listdir(character_dir):
            part_dir = os.path.join(character_dir, part_name)
            if not os.path.isdir(part_dir):
                continue

            png_files = [f for f in os.listdir(part_dir) if f.endswith('.png')]
            if not png_files:
                continue

            png_path = os.path.join(part_dir, png_files[0])
            pivot_x, pivot_y = self.calculate_optimal_pivot(png_path)

            self.update_part_pivot(part_dir, pivot_x, pivot_y)

            results[part_name] = {'pivot': [pivot_x, pivot_y], 'path': png_path}

        return results


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Modular Rigging System')
    parser.add_argument('command', choices=['create_structure', 'validate', 'auto_pivots', 'generate_rig'], help='Command')
    parser.add_argument('--character', help='Character ID')
    parser.add_argument('--parts_dir', help='Parts directory')

    args = parser.parse_args()

    rigging = RiggingSystem()

    if args.command == 'create_structure':
        if not args.character:
            print("Error: --character required")
            return
        result = rigging.create_part_structure(args.character)
        print(f"Created structure: {result}")

    elif args.command == 'validate':
        if not args.character:
            print("Error: --character required")
            return
        char_dir = os.path.join('assets/master_character', args.character)
        validator = PartValidator()
        result = validator.validate_character_directory(char_dir)
        print(json.dumps(result, indent=2))

    elif args.command == 'auto_pivots':
        if not args.character:
            print("Error: --character required")
            return
        char_dir = os.path.join('assets/master_character', args.character)
        editor = PivotEditor()
        result = editor.auto_set_pivots(char_dir)
        print(json.dumps(result, indent=2))

    elif args.command == 'generate_rig':
        if not args.character:
            print("Error: --character required")
            return
        skeleton = rigging.generate_skeleton_data(args.character)
        rig_script = rigging.generate_unity_rig_script(args.character, skeleton)

        output_dir = os.path.join('output/rigged', args.character)
        os.makedirs(output_dir, exist_ok=True)

        script_path = os.path.join(output_dir, f'{args.character}Skeleton.cs')
        with open(script_path, 'w') as f:
            f.write(rig_script)

        skeleton_path = os.path.join(output_dir, 'skeleton.json')
        with open(skeleton_path, 'w') as f:
            json.dump(skeleton, f, indent=2)

        print(f"Generated rig: {script_path}")


if __name__ == '__main__':
    main()