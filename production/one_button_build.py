import os
import json
import shutil
from typing import Dict, List, Optional, Tuple
from datetime import datetime

from auto_fix import AutoFixPipeline, AlignmentAutoFix, PaletteAutoFix, OutlineAutoFix, JitterAutoCorrection
from agents import AnimationAgent, ConsistencyAgent, PaletteAgent, AlignmentAgent
from skills import BuildSpritesheetSkill, CharacterBuilderSkill, PaletteSwapSkill
from hashing import SpriteHasher
from debug import VisualDebugger
from export import UnityExporter


class OneButtonBuildPipeline:
    def __init__(self, config: Dict = None):
        self.config = config or self.get_default_config()

        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)

        self.auto_fix = AutoFixPipeline(self.config)
        self.animation_agent = AnimationAgent(self.config.get('animation', {}))
        self.consistency_agent = ConsistencyAgent(self.config.get('consistency', {}))
        self.palette_agent = PaletteAgent(self.config.get('palette', {}))
        self.alignment_agent = AlignmentAgent(self.config.get('alignment', {}))

        self.build_spritesheet = BuildSpritesheetSkill(self.config.get('spritesheet', {}))
        self.character_builder = CharacterBuilderSkill(self.config.get('character', {}))
        self.palette_swap = PaletteSwapSkill(self.config.get('palette', {}))

        self.hasher = SpriteHasher(self.config.get('hashing', {}))
        self.debugger = VisualDebugger(self.config.get('debug', {}))
        self.unity_exporter = UnityExporter(self.config.get('unity', {}))

        self.base_output_dir = self.config.get('output_dir', 'output')
        self.assets_dir = self.config.get('assets_dir', 'assets')

    def get_default_config(self) -> Dict:
        return {
            'frame_width': 64,
            'frame_height': 64,
            'output_dir': 'output',
            'assets_dir': 'assets',
            'debug_dir': 'debug',
            'validation': {
                'jitter_threshold': 2.0,
                'silhouette_threshold': 0.85,
                'color_consistency_threshold': 0.8
            },
            'auto_fix': {
                'fix_alignment': True,
                'fix_palette': True,
                'fix_outline': True,
                'fix_jitter': True
            },
            'unity': {
                'pixels_per_unit': 64,
                'export_spritesheets': True,
                'export_animations': True,
                'generate_animators': True
            }
        }

    def build_character_from_config(self, config_path: str) -> Dict:
        if not os.path.exists(config_path):
            return {'success': False, 'error': f'Config not found: {config_path}'}

        with open(config_path, 'r') as f:
            config = json.load(f)

        character_id = config.get('character', 'character')
        output_dir = os.path.join(self.base_output_dir, character_id)
        os.makedirs(output_dir, exist_ok=True)

        self.log(f"Building character: {character_id}")

        result = {
            'character_id': character_id,
            'success': True,
            'timestamp': datetime.now().isoformat(),
            'steps': {}
        }

        parts_dir = os.path.join(self.assets_dir, 'parts', character_id)
        if os.path.exists(parts_dir):
            self.log(f"Assembling parts from {parts_dir}")
            frames = self.assemble_character_frames(config, parts_dir, output_dir)
            result['steps']['assembly'] = {'success': True, 'frames': frames}
        else:
            self.log(f"No parts directory found for {character_id}, generating placeholders")
            frames = self.generate_placeholder_frames(config, output_dir)
            result['steps']['assembly'] = {'success': True, 'frames': frames, 'note': 'Using placeholders'}

        fixed_frames = self.auto_fix_frames(frames)
        result['steps']['auto_fix'] = {'fixed': len(fixed_frames)}

        spritesheet_path = os.path.join(output_dir, f'{character_id}_spritesheet.png')
        ss_result = self.build_spritesheet.build_spritesheet(fixed_frames, spritesheet_path, 'horizontal')
        result['steps']['spritesheet'] = ss_result

        validation_result = self.validate_animation(fixed_frames)
        result['steps']['validation'] = validation_result

        unity_dir = os.path.join(output_dir, 'unity')
        unity_result = self.export_for_unity(fixed_frames, unity_dir, character_id)
        result['steps']['unity_export'] = unity_result

        debug_dir = os.path.join(output_dir, 'debug')
        debug_result = self.generate_debug_visuals(fixed_frames, debug_dir)
        result['steps']['debug'] = {'generated': len(debug_result) > 0}

        result['output_dir'] = output_dir
        result['spritesheet_path'] = spritesheet_path

        self.save_build_report(result, output_dir)

        return result

    def assemble_character_frames(self, config: Dict, parts_dir: str, output_dir: str) -> List[str]:
        frames = []

        animations = config.get('animations', {})

        idle_dir = os.path.join(parts_dir, 'idle')
        walk_dir = os.path.join(parts_dir, 'walk')

        for anim_name, anim_config in animations.items():
            frames_count = anim_config.get('frames', 4)
            fps = anim_config.get('fps', 8)

            anim_category = 'idle' if 'idle' in anim_name else 'walk' if 'walk' in anim_name else 'idle'
            source_dir = idle_dir if anim_category == 'idle' else walk_dir

            for direction in ['front', 'left', 'right', 'back']:
                for frame_idx in range(frames_count):
                    frame_path = self.find_matching_frame(source_dir, config.get('character'), anim_category, direction, frame_idx)

                    if frame_path and os.path.exists(frame_path):
                        output_path = os.path.join(output_dir, f'{anim_name}_{direction}_{frame_idx:02d}.png')

                        if frame_path != output_path:
                            shutil.copy2(frame_path, output_path)

                        frames.append(output_path)
                    else:
                        frame = self.generate_placeholder_frame(config, anim_name, direction, frame_idx)
                        if frame:
                            output_path = os.path.join(output_dir, f'{anim_name}_{direction}_{frame_idx:02d}.png')
                            frame.save(output_path)
                            frames.append(output_path)

        return frames

    def find_matching_frame(self, source_dir: str, character_id: str, anim_category: str, direction: str, frame_idx: int) -> Optional[str]:
        if not os.path.exists(source_dir):
            return None

        for f in os.listdir(source_dir):
            if not f.lower().endswith('.png'):
                continue

            if character_id in f and anim_category in f and direction in f:
                try:
                    frame_num = int(f.split('_')[-1].replace('.png', ''))
                    if frame_num == frame_idx:
                        return os.path.join(source_dir, f)
                except:
                    pass

                if f'_{frame_idx:02d}.' in f or f'_{frame_idx}.' in f:
                    return os.path.join(source_dir, f)

        return None

    def generate_placeholder_frame(self, config: Dict, anim_name: str, direction: str, frame_idx: int) -> Optional['Image.Image']:
        from PIL import Image, ImageDraw

        frame = Image.new('RGBA', (self.frame_width, self.frame_height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(frame)
        center_x = self.frame_width // 2
        center_y = self.frame_height // 2

        anim_category = 'walk' if 'walk' in anim_name else 'idle'
        walk_cycle = [0, 1, 0, -1, 0, 2]
        cycle_idx = frame_idx % len(walk_cycle)
        bob = walk_cycle[cycle_idx]

        body_color = tuple(config.get('palette', {}).get('primary', [139, 90, 43]))[:3]
        outline_color = tuple(config.get('palette', {}).get('outline', [26, 26, 26]))[:3]

        head_y = center_y - 14 + bob
        torso_y = center_y - 6 + bob
        legs_y = center_y + 6 + bob

        draw.ellipse([center_x - 10, head_y - 10, center_x + 10, head_y + 6], fill=body_color, outline=outline_color, width=1)

        if direction == 'front':
            draw.ellipse([center_x - 7, head_y - 4, center_x - 3, head_y], fill=(50, 50, 50, 255))
            draw.ellipse([center_x + 3, head_y - 4, center_x + 7, head_y], fill=(50, 50, 50, 255))
        elif direction == 'left':
            draw.ellipse([center_x - 7, head_y - 4, center_x - 3, head_y], fill=(50, 50, 50, 255))
        elif direction == 'right':
            draw.ellipse([center_x + 3, head_y - 4, center_x + 7, head_y], fill=(50, 50, 50, 255))

        draw.rectangle([center_x - 8, torso_y, center_x + 8, torso_y + 14], fill=body_color, outline=outline_color, width=1)

        draw.rectangle([center_x - 7, legs_y, center_x - 2, legs_y + 16], fill=body_color, outline=outline_color, width=1)
        draw.rectangle([center_x + 2, legs_y, center_x + 7, legs_y + 16], fill=body_color, outline=outline_color, width=1)

        return frame

    def generate_placeholder_frames(self, config: Dict, output_dir: str) -> List[str]:
        frames = []

        animations = config.get('animations', {})

        for anim_name, anim_config in animations.items():
            frames_count = anim_config.get('frames', 4)

            for direction in ['front', 'left', 'right', 'back']:
                for frame_idx in range(frames_count):
                    frame = self.generate_placeholder_frame(config, anim_name, direction, frame_idx)
                    if frame:
                        output_path = os.path.join(output_dir, f'{anim_name}_{direction}_{frame_idx:02d}.png')
                        frame.save(output_path)
                        frames.append(output_path)

        return frames

    def auto_fix_frames(self, frame_paths: List[str]) -> List[str]:
        auto_fix_config = self.config.get('auto_fix', {})

        if not any(auto_fix_config.values()):
            return frame_paths

        result = self.auto_fix.auto_fix_animation(frame_paths)

        fixed_frames = frame_paths

        if auto_fix_config.get('fix_jitter', True) and result.get('jitter', {}).get('fixed'):
            fixed_frames = result['jitter']['fixed']

        if auto_fix_config.get('fix_palette', True) and result.get('palette', {}).get('fixed'):
            fixed_frames = result['palette']['fixed']

        if auto_fix_config.get('fix_alignment', True) and result.get('alignment', {}).get('fixed'):
            fixed_frames = result['alignment']['fixed']

        return fixed_frames

    def validate_animation(self, frame_paths: List[str]) -> Dict:
        valid, errors, data = self.consistency_agent.check_animation_consistency(frame_paths)

        return {
            'valid': valid,
            'errors': errors,
            'consistency_score': data.get('overall_score', 0)
        }

    def export_for_unity(self, frame_paths: List[str], output_dir: str, character_id: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        exported = []
        for path in frame_paths:
            if os.path.exists(path):
                result = self.unity_exporter.export_sprite(path, output_dir)
                if result.get('success'):
                    exported.append(result)

        package_path = os.path.join(output_dir, f'{character_id}_package.zip')
        self.unity_exporter.package_for_unity(output_dir, package_path)

        spritesheet_path = os.path.join(output_dir, f'{character_id}_spritesheet.png')
        if frame_paths:
            self.build_spritesheet.build_spritesheet(frame_paths, spritesheet_path, 'horizontal')

        return {
            'exported_count': len(exported),
            'package_path': package_path,
            'spritesheet': spritesheet_path
        }

    def generate_debug_visuals(self, frame_paths: List[str], debug_dir: str) -> Dict:
        os.makedirs(debug_dir, exist_ok=True)

        results = self.debugger.generate_all_previews(frame_paths, debug_dir)

        grid_path = os.path.join(debug_dir, 'comparison_grid.png')
        self.debugger.create_frame_comparison_grid(frame_paths, grid_path)

        gif_path = os.path.join(debug_dir, 'preview.gif')
        self.debugger.create_animated_gif_preview(frame_paths, gif_path)

        return results

    def save_build_report(self, result: Dict, output_dir: str):
        report_path = os.path.join(output_dir, 'build_report.json')

        with open(report_path, 'w') as f:
            json.dump(result, f, indent=2)

    def log(self, message: str):
        timestamp = datetime.now().strftime('%H:%M:%S')
        print(f"[{timestamp}] {message}")

    def run_batch_build(self, character_configs: List[str]) -> Dict:
        results = {
            'total': len(character_configs),
            'successful': 0,
            'failed': 0,
            'characters': {}
        }

        for config_path in character_configs:
            character_id = os.path.splitext(os.path.basename(config_path))[0]

            try:
                result = self.build_character_from_config(config_path)
                results['characters'][character_id] = result

                if result.get('success', False):
                    results['successful'] += 1
                else:
                    results['failed'] += 1

            except Exception as e:
                results['characters'][character_id] = {'success': False, 'error': str(e)}
                results['failed'] += 1

        return results

    def quick_build(self, character_id: str) -> Dict:
        config_path = os.path.join('configs', 'characters', f'{character_id}.json')

        if not os.path.exists(config_path):
            return {'success': False, 'error': f'Config not found: {config_path}'}

        return self.build_character_from_config(config_path)

    def check_and_fix(self, input_dir: str) -> Dict:
        frame_files = self.get_frame_files(input_dir)

        if not frame_files:
            return {'success': False, 'error': 'No frames found'}

        duplicated_result = self.hasher.find_duplicates(frame_files)

        corrupted = self.hasher.detect_corrupted_sprites(frame_files)

        auto_fix_result = self.auto_fix.auto_fix_animation(frame_files)

        return {
            'success': True,
            'frames_checked': len(frame_files),
            'duplicates_found': duplicated_result.get('duplicates_found', 0),
            'corrupted': len(corrupted),
            'auto_fix_applied': bool(auto_fix_result.get('summary', {}).get('total_frames', 0)),
            'fix_summary': auto_fix_result.get('summary', {})
        }

    def get_frame_files(self, input_dir: str) -> List[str]:
        if not os.path.exists(input_dir):
            return []

        frame_files = []
        for f in os.listdir(input_dir):
            if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                frame_files.append(os.path.join(input_dir, f))

        return sorted(frame_files)


def main():
    import argparse

    parser = argparse.ArgumentParser(description='One-Button Build Pipeline')
    parser.add_argument('command', choices=['build', 'batch', 'check', 'debug'], help='Command to run')
    parser.add_argument('target', nargs='?', help='Character ID or directory')
    parser.add_argument('--config', help='Config file path')
    parser.add_argument('--output', help='Output directory')

    args = parser.parse_args()

    pipeline = OneButtonBuildPipeline()

    if args.command == 'build':
        if args.target:
            result = pipeline.quick_build(args.target)
            print(json.dumps(result, indent=2))
        else:
            print("Error: Character ID required")

    elif args.command == 'batch':
        if args.target and os.path.isdir(args.target):
            configs = []
            for f in os.listdir(args.target):
                if f.endswith('.json'):
                    configs.append(os.path.join(args.target, f))

            result = pipeline.run_batch_build(configs)
            print(json.dumps(result, indent=2))
        else:
            print("Error: Directory with configs required")

    elif args.command == 'check':
        if args.target and os.path.isdir(args.target):
            result = pipeline.check_and_fix(args.target)
            print(json.dumps(result, indent=2))
        else:
            print("Error: Directory required")

    elif args.command == 'debug':
        if args.target and os.path.isdir(args.target):
            frames = pipeline.get_frame_files(args.target)
            debug_dir = os.path.join(args.target, 'debug')
            result = pipeline.generate_debug_visuals(frames, debug_dir)
            print(json.dumps(result, indent=2))
        else:
            print("Error: Directory required")


if __name__ == '__main__':
    main()