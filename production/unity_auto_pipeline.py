import os
import json
from typing import Dict, List, Optional
from PIL import Image

from export import UnityExporter
from skills import BuildSpritesheetSkill
from agents import AnimationAgent


class UnityAutoPipeline:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.unity_base_path = self.config.get('unity_base_path', 'UnityProject/Assets/GeneratedSprites')
        self.pixels_per_unit = self.config.get('pixels_per_unit', 64)
        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)

        self.exporter = UnityExporter(self.config.get('unity', {}))
        self.spritesheet_builder = BuildSpritesheetSkill(self.config.get('spritesheet', {}))
        self.animation_agent = AnimationAgent(self.config.get('animation', {}))

    def export_character_for_unity(self, character_id: str, frames_by_animation: Dict[str, List[str]], output_base: str = None) -> Dict:
        output_base = output_base or self.unity_base_path
        char_dir = os.path.join(output_base, character_id)
        os.makedirs(char_dir, exist_ok=True)

        result = {
            'character_id': character_id,
            'success': True,
            'sprites': [],
            'animations': {},
            'spritesheets': [],
            'animators': []
        }

        for anim_name, frame_paths in frames_by_animation.items():
            anim_frames = []

            for i, frame_path in enumerate(frame_paths):
                if not os.path.exists(frame_path):
                    continue

                sprite_name = f'{character_id}_{anim_name}_f{i:02d}'
                sprite_output = os.path.join(char_dir, 'sprites')
                os.makedirs(sprite_output, exist_ok=True)

                export_result = self.exporter.export_sprite(
                    frame_path,
                    sprite_output,
                    sprite_name
                )

                if export_result.get('success'):
                    result['sprites'].append({
                        'name': sprite_name,
                        'path': export_result.get('sprite_meta', {}).get('sprite_name')
                    })
                    anim_frames.append(export_result.get('sprite_meta', {}).get('sprite_name'))

            spritesheet_path = os.path.join(char_dir, f'{character_id}_{anim_name}_spritesheet.png')
            ss_result = self.spritesheet_builder.build_spritesheet(
                frame_paths,
                spritesheet_path,
                'horizontal'
            )

            if ss_result.get('success'):
                result['spritesheets'].append({
                    'animation': anim_name,
                    'path': spritesheet_path
                })

            anim_clip = self.create_animation_clip_data(anim_name, anim_frames)
            result['animations'][anim_name] = anim_clip

            animator_data = self.create_animator_controller(character_id, anim_name, anim_frames)
            result['animators'].append(animator_data)

        metadata = {
            'character_id': character_id,
            'exported_at': self.get_timestamp(),
            'frame_width': self.frame_width,
            'frame_height': self.frame_height,
            'pixels_per_unit': self.pixels_per_unit,
            'sprites': result['sprites'],
            'animations': result['animations'],
            'spritesheets': result['spritesheets'],
            'animators': result['animators']
        }

        metadata_path = os.path.join(char_dir, f'{character_id}_unity_metadata.json')
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2)

        result['metadata_path'] = metadata_path

        return result

    def create_animation_clip_data(self, anim_name: str, frame_names: List[str]) -> Dict:
        return {
            'name': f'{anim_name}_clip',
            'frames': frame_names,
            'sample_rate': 8,
            'wrap_mode': 'loop'
        }

    def create_animator_controller(self, character_id: str, anim_name: str, frame_names: List[str]) -> Dict:
        return {
            'name': f'{character_id}_{anim_name}_controller',
            'animation_clip': f'{anim_name}_clip',
            'states': [
                {
                    'name': 'Default',
                    'speed': 1.0,
                    'motion': f'{anim_name}_clip'
                }
            ],
            'parameters': [
                {'name': 'Speed', 'type': 'Float', 'defaultValue': 0},
                {'name': 'Direction', 'type': 'Float', 'defaultValue': 0}
            ]
        }

    def generate_sprite_atlas_config(self, character_id: str, sprites: List[Dict], output_dir: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        atlas_config = {
            'atlas_name': f'{character_id}_Atlas',
            'sprites': [s['name'] for s in sprites],
            'settings': {
                'filter_mode': 'point',
                'compression': 'none',
                'max_size': 2048,
                'allow_rotation': False,
                'tight_padding': 2
            }
        }

        config_path = os.path.join(output_dir, f'{character_id}_atlas_config.json')
        with open(config_path, 'w') as f:
            json.dump(atlas_config, f, indent=2)

        return {
            'success': True,
            'atlas_name': atlas_config['atlas_name'],
            'sprite_count': len(sprites),
            'config_path': config_path
        }

    def export_all_characters(self, characters: Dict[str, List[str]], output_base: str = None) -> Dict:
        results = {}

        for character_id, frame_paths in characters.items():
            frames_by_animation = self.group_frames_by_animation(frame_paths)

            result = self.export_character_for_unity(character_id, frames_by_animation, output_base)
            results[character_id] = result

        manifest = {
            'exported_at': self.get_timestamp(),
            'characters': list(characters.keys()),
            'total_characters': len(characters),
            'results': results
        }

        output_base = output_base or self.unity_base_path
        manifest_path = os.path.join(output_base, 'manifest.json')
        os.makedirs(os.path.dirname(manifest_path), exist_ok=True)

        with open(manifest_path, 'w') as f:
            json.dump(manifest, f, indent=2)

        return manifest

    def group_frames_by_animation(self, frame_paths: List[str]) -> Dict:
        animations = {}

        for path in frame_paths:
            filename = os.path.basename(path)
            parts = filename.split('_')

            if len(parts) >= 2:
                anim_name = parts[0]
                if anim_name not in animations:
                    animations[anim_name] = []
                animations[anim_name].append(path)

        return animations

    def generate_csharp_scripts(self, character_id: str, animations: List[str], output_dir: str) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        scripts = []

        animator_script = self.generate_animator_script(character_id, animations)
        script_path = os.path.join(output_dir, f'{character_id}Animator.cs')
        with open(script_path, 'w') as f:
            f.write(animator_script)
        scripts.append(script_path)

        sprite_manager = self.generate_sprite_manager_script(character_id)
        manager_path = os.path.join(output_dir, f'{character_id}Sprites.cs')
        with open(manager_path, 'w') as f:
            f.write(sprite_manager)
        scripts.append(manager_path)

        return scripts

    def generate_animator_script(self, character_id: str, animations: List[str]) -> str:
        animations_enum = ', '.join(f'"{a}"' for a in animations)

        return f'''using UnityEngine;

public class {character_id}Animator : MonoBehaviour
{{
    public enum AnimationState {{ {animations_enum} }}

    public AnimationState currentState = AnimationState.{animations[0] if animations else "idle"};
    public float transitionSpeed = 0.1f;

    private SpriteRenderer spriteRenderer;
    private float animationTimer;
    private int currentFrame;

    void Start()
    {{
        spriteRenderer = GetComponent<SpriteRenderer>();
        PlayAnimation(currentState);
    }}

    void Update()
    {{
        // Animation timing handled by external animation controller
    }}

    public void PlayAnimation(AnimationState newState)
    {{
        if (newState != currentState)
        {{
            currentState = newState;
            currentFrame = 0;
            animationTimer = 0f;
        }}
    }}
}}
'''

    def generate_sprite_manager_script(self, character_id: str) -> str:
        return f'''using UnityEngine;
using System.Collections.Generic;

public class {character_id}Sprites : MonoBehaviour
{{
    public static {character_id}Sprites Instance {{ get; private set; }}

    private Dictionary<string, Sprite[]> animationSprites = new Dictionary<string, Sprite[]>();

    void Awake()
    {{
        if (Instance == null)
        {{
            Instance = this;
        }}
        else
        {{
            Destroy(gameObject);
        }}
    }}

    public void LoadSprites()
    {{
        // Load sprites from GeneratedSprites/{character_id}/sprites/
        // This should be auto-generated based on exported sprites
    }}

    public Sprite[] GetAnimationFrames(string animationName)
    {{
        if (animationSprites.ContainsKey(animationName))
        {{
            return animationSprites[animationName];
        }}
        return null;
    }}
}}
'''

    def get_timestamp(self) -> str:
        from datetime import datetime
        return datetime.now().isoformat()

    def setup_unity_project_structure(self, output_base: str = None) -> Dict:
        output_base = output_base or self.unity_base_path

        dirs = [
            output_base,
            os.path.join(output_base, 'Sprites'),
            os.path.join(output_base, 'Animations'),
            os.path.join(output_base, 'Prefabs'),
            os.path.join(output_base, 'Scripts')
        ]

        for d in dirs:
            os.makedirs(d, exist_ok=True)

        return {
            'success': True,
            'created_directories': dirs
        }


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Unity Auto Pipeline')
    parser.add_argument('command', choices=['setup', 'export', 'generate'], help='Command')
    parser.add_argument('--character', help='Character ID')
    parser.add_argument('--frames', help='Comma-separated frame paths')
    parser.add_argument('--output', help='Output directory')

    args = parser.parse_args()

    pipeline = UnityAutoPipeline()

    if args.command == 'setup':
        result = pipeline.setup_unity_project_structure(args.output)
        print(json.dumps(result, indent=2))

    elif args.command == 'export':
        if args.character and args.frames:
            frames = args.frames.split(',')
            frames_by_anim = pipeline.group_frames_by_animation(frames)
            result = pipeline.export_character_for_unity(args.character, frames_by_anim, args.output)
            print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()