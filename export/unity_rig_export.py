import os
import json
from typing import Dict, List, Optional
from PIL import Image
import zipfile
import shutil


class UnityRigExporter:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.output_base = self.config.get('output_base', 'UnityProject/Assets/GeneratedCharacters')
        self.resolution = self.config.get('resolution', 512)
        self.pixels_per_unit = self.config.get('pixels_per_unit', 512)

    def export_character_for_unity(self, character_id: str, parts_dir: str, output_dir: str = None) -> Dict:
        output_dir = output_dir or os.path.join(self.output_base, character_id)
        os.makedirs(output_dir, exist_ok=True)

        result = {
            'character_id': character_id,
            'success': True,
            'exported_parts': [],
            'sprite_meta': {},
            'prefab_data': {}
        }

        if not os.path.exists(parts_dir):
            return {'success': False, 'error': f'Parts directory not found: {parts_dir}'}

        for part_name in os.listdir(parts_dir):
            part_dir = os.path.join(parts_dir, part_name)
            if not os.path.isdir(part_dir):
                continue

            part_export = self.export_part(part_name, part_dir, output_dir)
            if part_export:
                result['exported_parts'].append(part_export)

        prefab_data = self.generate_prefab_data(character_id, result['exported_parts'])
        result['prefab_data'] = prefab_data

        prefab_path = os.path.join(output_dir, f'{character_id}Prefab.json')
        with open(prefab_path, 'w') as f:
            json.dump(prefab_data, f, indent=2)

        self.create_unity_setup_script(character_id, output_dir)

        package_path = os.path.join(output_dir, f'{character_id}_package.zip')
        self.create_unity_package(output_dir, package_path)

        result['prefab_path'] = prefab_path
        result['package_path'] = package_path

        return result

    def export_part(self, part_name: str, part_dir: str, output_dir: str) -> Optional[Dict]:
        png_files = [f for f in os.listdir(part_dir) if f.endswith('.png') and f != 'metadata.json']

        if not png_files:
            return None

        sprites_out = os.path.join(output_dir, 'Sprites', part_name)
        os.makedirs(sprites_out, exist_ok=True)

        exported_variants = []

        for png_file in png_files:
            src_path = os.path.join(part_dir, png_file)
            dst_path = os.path.join(sprites_out, png_file)

            shutil.copy2(src_path, dst_path)

            sprite_meta = self.generate_sprite_metadata(part_name, png_file, dst_path)
            meta_path = dst_path + '.meta.json'
            with open(meta_path, 'w') as f:
                json.dump(sprite_meta, f, indent=2)

            exported_variants.append({
                'file': png_file,
                'path': dst_path,
                'sprite_meta': sprite_meta
            })

        metadata_path = os.path.join(part_dir, 'metadata.json')
        part_config = {}
        if os.path.exists(metadata_path):
            with open(metadata_path, 'r') as f:
                part_config = json.load(f)

        return {
            'part_name': part_name,
            'variants': exported_variants,
            'config': part_config
        }

    def generate_sprite_metadata(self, part_name: str, filename: str, path: str) -> Dict:
        img = Image.open(path)
        width, height = img.size

        return {
            'sprite_name': f'{part_name}_{filename.replace(".png", "")}',
            'rect': {
                'x': 0,
                'y': 0,
                'width': width,
                'height': height
            },
            'pivot': {
                'x': 0.5,
                'y': 0.5
            },
            'pixels_per_unit': self.pixels_per_unit,
            'filter_mode': 'point',
            'compression': 'none',
            'sprite_type': 'Single',
            'generate_physics': False
        }

    def generate_prefab_data(self, character_id: str, exported_parts: List[Dict]) -> Dict:
        bones = self.generate_bone_hierarchy()

        sprite_renderers = []
        for part in exported_parts:
            part_name = part['part_name']
            for variant in part['variants']:
                sprite_renderers.append({
                    'part_name': part_name,
                    'sprite_name': variant['sprite_meta']['sprite_name'],
                    'sorting_layer': 'Default',
                    'order_in_layer': self.get_layer_order(part_name)
                })

        return {
            'character_id': character_id,
            'prefab_version': '1.0',
            'sprite_renderers': sprite_renderers,
            'bones': bones,
            'settings': {
                'pixels_per_unit': self.pixels_per_unit,
                'filter_mode': 'point',
                'compression': 'none'
            }
        }

    def get_layer_order(self, part_name: str) -> int:
        layer_orders = {
            'background': 0,
            'cloaks': 1,
            'boots': 2,
            'leg_left': 3,
            'leg_right': 4,
            'thigh_left': 5,
            'thigh_right': 6,
            'torso': 7,
            'belt': 8,
            'upper_arm_left': 9,
            'upper_arm_right': 10,
            'lower_arm_left': 11,
            'lower_arm_right': 12,
            'hand_left': 13,
            'hand_right': 14,
            'head': 15,
            'hair': 16,
            'beard': 17,
            'accessories': 18,
            'foreground': 19
        }
        return layer_orders.get(part_name, 10)

    def generate_bone_hierarchy(self) -> List[Dict]:
        bones = [
            {'name': 'root', 'parent': None, 'position': [0.5, 0.5]},
            {'name': 'torso', 'parent': 'root', 'position': [0.5, 0.4]},
            {'name': 'head', 'parent': 'torso', 'position': [0.5, 0.7]},
            {'name': 'upper_arm_left', 'parent': 'torso', 'position': [0.35, 0.5]},
            {'name': 'upper_arm_right', 'parent': 'torso', 'position': [0.65, 0.5]},
            {'name': 'lower_arm_left', 'parent': 'upper_arm_left', 'position': [0.25, 0.45]},
            {'name': 'lower_arm_right', 'parent': 'upper_arm_right', 'position': [0.75, 0.45]},
            {'name': 'hand_left', 'parent': 'lower_arm_left', 'position': [0.2, 0.35]},
            {'name': 'hand_right', 'parent': 'lower_arm_right', 'position': [0.8, 0.35]},
            {'name': 'thigh_left', 'parent': 'torso', 'position': [0.45, 0.25]},
            {'name': 'thigh_right', 'parent': 'torso', 'position': [0.55, 0.25]},
            {'name': 'leg_left', 'parent': 'thigh_left', 'position': [0.42, 0.12]},
            {'name': 'leg_right', 'parent': 'thigh_right', 'position': [0.58, 0.12]},
            {'name': 'foot_left', 'parent': 'leg_left', 'position': [0.42, 0.02]},
            {'name': 'foot_right', 'parent': 'leg_right', 'position': [0.58, 0.02]}
        ]
        return bones

    def create_unity_setup_script(self, character_id: str, output_dir: str):
        setup_script = f'''
using UnityEngine;
using UnityEngine.Experimental.U2D.Animation;
using UnityEngine.UI;

public class {character_id}Setup : MonoBehaviour
{{
    public SpriteLibraryAsset spriteLibrary;
    public GameObject characterRoot;

    void Start()
    {{
        SetupCharacter();
    }}

    void SetupCharacter()
    {{
        if (spriteLibrary == null)
        {{
            Debug.LogWarning("SpriteLibrary not assigned for {character_id}");
            return;
        }}

        SpriteLibrary library = characterRoot.AddComponent<SpriteLibrary>();
        library.spriteLibraryAsset = spriteLibrary;

        var categoryGroup = characterRoot.GetComponent<SpriteLibraryGroup>();
        if (categoryGroup == null)
        {{
            categoryGroup = characterRoot.AddComponent<SpriteLibraryGroup>();
        }}

        Debug.Log("{character_id} setup complete");
    }}

    public void SetCategory(string category, string label)
    {{
        if (spriteLibrary != null)
        {{
            spriteLibrary.GetCategoryLabelNames(category);
        }}
    }}
}}
'''

        script_path = os.path.join(output_dir, f'{character_id}Setup.cs')
        with open(script_path, 'w') as f:
            f.write(setup_script)

    def create_unity_package(self, source_dir: str, package_path: str):
        with zipfile.ZipFile(package_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(source_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, source_dir)
                    zipf.write(file_path, arcname)


class SpriteSlicer:
    def __init__(self, config: Dict = None):
        self.config = config or {}

    def slice_spritesheet(self, spritesheet_path: str, slice_width: int, slice_height: int, output_dir: str) -> List[Dict]:
        if not os.path.exists(spritesheet_path):
            return []

        img = Image.open(spritesheet_path)
        width, height = img.size

        cols = width // slice_width
        rows = height // slice_height

        os.makedirs(output_dir, exist_ok=True)

        slices = []

        for row in range(rows):
            for col in range(cols):
                x = col * slice_width
                y = row * slice_height

                frame = img.crop((x, y, x + slice_width, y + slice_height))

                slice_name = f'slice_{row:02d}_{col:02d}.png'
                output_path = os.path.join(output_dir, slice_name)
                frame.save(output_path)

                slices.append({
                    'name': slice_name,
                    'path': output_path,
                    'row': row,
                    'col': col,
                    'rect': {'x': x, 'y': y, 'w': slice_width, 'h': slice_height}
                })

        return slices

    def generate_slice_metadata(self, slices: List[Dict], output_path: str):
        metadata = {
            'slice_count': len(slices),
            'slices': slices
        }

        with open(output_path, 'w') as f:
            json.dump(metadata, f, indent=2)


class PartSeparator:
    def __init__(self, config: Dict = None):
        self.config = config or {}

    def separate_layers_from_psd(self, psd_path: str, output_dir: str) -> Dict:
        try:
            from psd_tools import PSDImage
        except ImportError:
            return {'error': 'psd_tools not installed. Run: pip install psd_tools'}

        if not os.path.exists(psd_path):
            return {'error': f'PSD not found: {psd_path}'}

        psd = PSDImage.open(psd_path)

        os.makedirs(output_dir, exist_ok=True)

        layers = {}

        for layer in psd:
            if layer.is_visible():
                layer_img = layer.composite()
                if layer_img:
                    safe_name = self.sanitize_layer_name(layer.name)
                    layer_path = os.path.join(output_dir, f'{safe_name}.png')
                    layer_img.save(layer_path)
                    layers[layer.name] = layer_path

        return {
            'success': True,
            'layers': layers,
            'layer_count': len(layers)
        }

    def sanitize_layer_name(self, name: str) -> str:
        return name.lower().replace(' ', '_').replace('_layer', '')

    def auto_separate_character(self, character_image_path: str, output_dir: str) -> Dict:
        if not os.path.exists(character_image_path):
            return {'error': f'Image not found: {character_image_path}'}

        img = Image.open(character_image_path).convert('RGBA')
        arr = np.array(img)

        os.makedirs(output_dir, exist_ok=True)

        height = img.height
        head_region = arr[:height//3, :, :]
        torso_region = arr[height//3:2*height//3, :, :]
        legs_region = arr[2*height//3:, :, :]

        head_path = os.path.join(output_dir, 'head.png')
        Image.fromarray(head_region).save(head_path)

        torso_path = os.path.join(output_dir, 'torso.png')
        Image.fromarray(torso_region).save(torso_path)

        legs_path = os.path.join(output_dir, 'legs.png')
        Image.fromarray(legs_region).save(legs_path)

        return {
            'success': True,
            'parts': {
                'head': head_path,
                'torso': torso_path,
                'legs': legs_path
            }
        }


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Unity Rig Exporter')
    parser.add_argument('command', choices=['export', 'slice', 'separate'], help='Command')
    parser.add_argument('--character', help='Character ID')
    parser.add_argument('--parts_dir', help='Parts directory')
    parser.add_argument('--input', help='Input file/path')
    parser.add_argument('--output', help='Output path')

    args = parser.parse_args()

    exporter = UnityRigExporter()

    if args.command == 'export':
        if not args.character or not args.parts_dir:
            print("Error: --character and --parts_dir required")
            return
        result = exporter.export_character_for_unity(args.character, args.parts_dir, args.output)
        print(json.dumps(result, indent=2))

    elif args.command == 'slice':
        if not args.input or not args.output:
            print("Error: --input and --output required")
            return
        slicer = SpriteSlicer()
        slices = slicer.slice_spritesheet(args.input, 512, 512, args.output)
        print(json.dumps({'slices': len(slices)}, indent=2))

    elif args.command == 'separate':
        if not args.input or not args.output:
            print("Error: --input and --output required")
            return
        separator = PartSeparator()
        result = separator.auto_separate_character(args.input, args.output)
        print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()