import os
import sys
import json
import argparse
from typing import Dict, List

from rigging import RiggingSystem, PartValidator, PivotEditor
from assembly import CharacterAssembler, CharacterVariationBuilder
from export.unity_rig_export import UnityRigExporter, SpriteSlicer, PartSeparator


def run_create_structure(character_id: str) -> Dict:
    rigging = RiggingSystem()
    result = rigging.create_part_structure(character_id)
    return {'success': True, 'path': result}


def run_validate_character(character_id: str) -> Dict:
    char_dir = os.path.join('assets/master_character', character_id)
    validator = PartValidator()
    result = validator.validate_character_directory(char_dir)
    return result


def run_auto_pivots(character_id: str) -> Dict:
    char_dir = os.path.join('assets/master_character', character_id)
    editor = PivotEditor()
    result = editor.auto_set_pivots(char_dir)
    return {'success': True, 'pivots': result}


def run_generate_rig(character_id: str) -> Dict:
    rigging = RiggingSystem()
    skeleton = rigging.generate_skeleton_data(character_id)

    output_dir = os.path.join('output/rigged', character_id)
    os.makedirs(output_dir, exist_ok=True)

    rig_script = rigging.generate_unity_rig_script(character_id, skeleton)
    script_path = os.path.join(output_dir, f'{character_id}Skeleton.cs')
    with open(script_path, 'w') as f:
        f.write(rig_script)

    skeleton_path = os.path.join(output_dir, 'skeleton.json')
    with open(skeleton_path, 'w') as f:
        json.dump(skeleton, f, indent=2)

    return {'success': True, 'script': script_path, 'skeleton': skeleton_path}


def run_assemble(character_id: str, variant: str = 'default', palette: str = None) -> Dict:
    assembler = CharacterAssembler()
    success, result = assembler.assemble_character(character_id, variant, palette)
    return {'success': success, 'path': result}


def run_generate_variants(character_id: str) -> Dict:
    assembler = CharacterAssembler()
    result = assembler.generate_variants(character_id)
    return result


def run_create_variation(base_character: str, variation_type: str, params: Dict) -> Dict:
    builder = CharacterVariationBuilder()
    variation = builder.build_variation_config(base_character, variation_type, params)
    success = builder.save_variation(variation)
    return {'success': success, 'variation_id': variation.get('character')}


def run_export_unity(character_id: str, parts_dir: str = None, output: str = None) -> Dict:
    if parts_dir is None:
        parts_dir = os.path.join('assets/master_character', character_id)

    exporter = UnityRigExporter()
    result = exporter.export_character_for_unity(character_id, parts_dir, output)
    return result


def run_slice_spritesheet(spritesheet_path: str, width: int, height: int, output_dir: str) -> Dict:
    slicer = SpriteSlicer()
    slices = slicer.slice_spritesheet(spritesheet_path, width, height, output_dir)

    meta_path = os.path.join(output_dir, 'slices_metadata.json')
    slicer.generate_slice_metadata(slices, meta_path)

    return {'success': True, 'slice_count': len(slices), 'metadata': meta_path}


def run_separate_parts(image_path: str, output_dir: str) -> Dict:
    separator = PartSeparator()
    result = separator.auto_separate_character(image_path, output_dir)
    return result


def run_build_legacy(character_id: str, config_dir: str = None) -> Dict:
    from production import OneButtonBuildPipeline
    pipeline = OneButtonBuildPipeline()

    if config_dir:
        config_path = os.path.join(config_dir, f'{character_id}.json')
    else:
        config_path = os.path.join('configs', 'characters', f'{character_id}.json')

    if not os.path.exists(config_path):
        return {'success': False, 'error': f'Config not found: {config_path}'}

    result = pipeline.build_character_from_config(config_path)
    return result


def main():
    parser = argparse.ArgumentParser(
        description='Modular 2D Character Rigging Pipeline for Unity',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
New Modular Pipeline Commands:
  python main.py create-structure <character_id>
  python main.py validate <character_id>
  python main.py auto-pivots <character_id>
  python main.py generate-rig <character_id>
  python main.py assemble <character_id> [--variant default] [--palette default]
  python main.py variants <character_id>
  python main.py variation <base_character> <variation_type>
  python main.py export-unity <character_id> [--parts_dir <path>] [--output <path>]
  python main.py slice <spritesheet.png> --width 512 --height 512 --output <dir>
  python main.py separate <image.png> --output <dir>

Legacy Pipeline (frame-based):
  python main.py build <character_id>
  python main.py batch <config_dir>
        '''
    )

    subparsers = parser.add_subparsers(dest='command', help='Available commands')

    structure_parser = subparsers.add_parser('create-structure', help='Create part directory structure')
    structure_parser.add_argument('character_id', help='Character ID')

    validate_parser = subparsers.add_parser('validate', help='Validate character parts')
    validate_parser.add_argument('character_id', help='Character ID')

    pivots_parser = subparsers.add_parser('auto-pivots', help='Auto-set pivot points')
    pivots_parser.add_argument('character_id', help='Character ID')

    rig_parser = subparsers.add_parser('generate-rig', help='Generate Unity rig scripts')
    rig_parser.add_argument('character_id', help='Character ID')

    assemble_parser = subparsers.add_parser('assemble', help='Assemble character from parts')
    assemble_parser.add_argument('character_id', help='Character ID')
    assemble_parser.add_argument('--variant', default='default', help='Variant name')
    assemble_parser.add_argument('--palette', help='Palette name')

    variants_parser = subparsers.add_parser('variants', help='Generate character variants')
    variants_parser.add_argument('character_id', help='Character ID')

    variation_parser = subparsers.add_parser('variation', help='Create character variation')
    variation_parser.add_argument('base_character', help='Base character ID')
    variation_parser.add_argument('variation_type', help='Variation type (armor, cloth, etc)')
    variation_parser.add_argument('--palette', help='Custom palette JSON')

    export_parser = subparsers.add_parser('export-unity', help='Export character to Unity')
    export_parser.add_argument('character_id', help='Character ID')
    export_parser.add_argument('--parts_dir', help='Parts directory override')
    export_parser.add_argument('--output', help='Output directory')

    slice_parser = subparsers.add_parser('slice', help='Slice spritesheet into parts')
    slice_parser.add_argument('spritesheet', help='Spritesheet path')
    slice_parser.add_argument('--width', type=int, default=512, help='Slice width')
    slice_parser.add_argument('--height', type=int, default=512, help='Slice height')
    slice_parser.add_argument('--output', required=True, help='Output directory')

    separate_parser = subparsers.add_parser('separate', help='Auto-separate character parts')
    separate_parser.add_argument('image', help='Character image path')
    separate_parser.add_argument('--output', required=True, help='Output directory')

    build_parser = subparsers.add_parser('build', help='Legacy: Build character (frame-based)')
    build_parser.add_argument('character_id', help='Character ID')
    build_parser.add_argument('--config-dir', help='Config directory')

    batch_parser = subparsers.add_parser('batch', help='Legacy: Batch build')
    batch_parser.add_argument('config_dir', help='Config directory')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    result = None

    try:
        if args.command == 'create-structure':
            result = run_create_structure(args.character_id)

        elif args.command == 'validate':
            result = run_validate_character(args.character_id)

        elif args.command == 'auto-pivots':
            result = run_auto_pivots(args.character_id)

        elif args.command == 'generate-rig':
            result = run_generate_rig(args.character_id)

        elif args.command == 'assemble':
            result = run_assemble(args.character_id, args.variant, args.palette)

        elif args.command == 'variants':
            result = run_generate_variants(args.character_id)

        elif args.command == 'variation':
            params = {}
            if args.palette:
                with open(args.palette, 'r') as f:
                    params['palette'] = json.load(f)
            result = run_create_variation(args.base_character, args.variation_type, params)

        elif args.command == 'export-unity':
            result = run_export_unity(args.character_id, args.parts_dir, args.output)

        elif args.command == 'slice':
            result = run_slice_spritesheet(args.spritesheet, args.width, args.height, args.output)

        elif args.command == 'separate':
            result = run_separate_parts(args.image, args.output)

        elif args.command == 'build':
            result = run_build_legacy(args.character_id, args.config_dir)

        elif args.command == 'batch':
            from production import OneButtonBuildPipeline
            pipeline = OneButtonBuildPipeline()
            configs = []
            for f in os.listdir(args.config_dir):
                if f.endswith('.json'):
                    configs.append(os.path.join(args.config_dir, f))
            result = pipeline.run_batch_build(configs)

    except Exception as e:
        result = {'success': False, 'error': str(e)}

    if result:
        print(json.dumps(result, indent=2, default=str))


if __name__ == '__main__':
    main()