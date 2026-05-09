import os
import json
import zipfile
import shutil
from typing import Dict, List, Tuple, Optional
from PIL import Image


class UnityExporter:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.default_pixels_per_unit = self.config.get('pixels_per_unit', 64)
        self.default_filter_mode = self.config.get('filter_mode', 'point')
        self.default_compression = self.config.get('compression', 'none')

    def export_sprite(self, sprite_path: str, output_dir: str, sprite_name: str = None, metadata: Dict = None) -> Dict:
        if not os.path.exists(sprite_path):
            return {'error': f'Sprite not found: {sprite_path}', 'success': False}

        os.makedirs(output_dir, exist_ok=True)

        sprite_name = sprite_name or os.path.splitext(os.path.basename(sprite_path))[0]

        metadata = metadata or {}
        metadata.update({
            'sprite_name': sprite_name,
            'original_path': sprite_path,
            'pixels_per_unit': metadata.get('pixels_per_unit', self.default_pixels_per_unit)
        })

        img = Image.open(sprite_path)

        sprite_meta = {
            'sprite_name': sprite_name,
            'rect': {
                'x': 0,
                'y': 0,
                'width': img.width,
                'height': img.height
            },
            'pivot': metadata.get('pivot', {'x': 0.5, 'y': 0.5}),
            'pixels_per_unit': metadata['pixels_per_unit'],
            'filter_mode': metadata.get('filter_mode', self.default_filter_mode),
            'compression': metadata.get('compression', self.default_compression)
        }

        meta_path = os.path.join(output_dir, f'{sprite_name}.meta.json')
        with open(meta_path, 'w') as f:
            json.dump(sprite_meta, f, indent=2)

        return {
            'success': True,
            'sprite_name': sprite_name,
            'output_dir': output_dir,
            'sprite_meta': sprite_meta
        }

    def export_spritesheet(self, spritesheet_path: str, output_dir: str, frames: List[Dict], sprite_sheet_name: str = None) -> Dict:
        if not os.path.exists(spritesheet_path):
            return {'error': f'Spritesheet not found: {spritesheet_path}', 'success': False}

        os.makedirs(output_dir, exist_ok=True)

        sprite_sheet_name = sprite_sheet_name or os.path.splitext(os.path.basename(spritesheet_path))[0]

        spritesheet_meta = {
            'sprite_sheet_name': sprite_sheet_name,
            'frames': frames,
            'exported_at': self.get_timestamp()
        }

        meta_path = os.path.join(output_dir, f'{sprite_sheet_name}_spritesheet.meta.json')
        with open(meta_path, 'w') as f:
            json.dump(spritesheet_meta, f, indent=2)

        return {
            'success': True,
            'sprite_sheet_name': sprite_sheet_name,
            'output_dir': output_dir,
            'frame_count': len(frames)
        }

    def export_animation(self, animation_data: Dict, output_dir: str) -> Dict:
        anim_name = animation_data.get('name', 'animation')
        frames = animation_data.get('frames', [])

        os.makedirs(output_dir, exist_ok=True)

        anim_controller = self.create_animator_controller(anim_name, len(frames))
        controller_path = os.path.join(output_dir, f'{anim_name}_controller.controller')
        with open(controller_path, 'w') as f:
            json.dump(anim_controller, f, indent=2)

        animation_clip = self.create_animation_clip(anim_name, len(frames), animation_data.get('fps', 8))
        clip_path = os.path.join(output_dir, f'{anim_name}_clip.anim')
        with open(clip_path, 'w') as f:
            json.dump(animation_clip, f, indent=2)

        return {
            'success': True,
            'animation_name': anim_name,
            'controller_path': controller_path,
            'clip_path': clip_path,
            'frame_count': len(frames)
        }

    def create_animator_controller(self, name: str, frame_count: int) -> Dict:
        return {
            'name': name,
            'states': [
                {
                    'name': 'Default',
                    'speed': 1.0,
                    'motion': f'{name}_clip'
                }
            ],
            'parameters': [
                {'name': 'Speed', 'type': 'Float'},
                {'name': 'Direction', 'type': 'Float'}
            ]
        }

    def create_animation_clip(self, name: str, frame_count: int, fps: int) -> Dict:
        frame_duration = 1.0 / fps

        return {
            'name': f'{name}_clip',
            'frame_count': frame_count,
            'fps': fps,
            'frame_duration': frame_duration,
            'sample_rate': fps,
            'wrap_mode': 'loop'
        }

    def export_character(self, character_metadata: Dict, sprites_dir: str, output_dir: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        character_id = character_metadata.get('id', 'character')

        frames = character_metadata.get('frames', {})

        sprites_list = []
        for anim_name, anim_frames in frames.items():
            for direction, frame_path in anim_frames.items():
                if os.path.exists(frame_path):
                    sprites_list.append({
                        'animation': anim_name,
                        'direction': direction,
                        'path': frame_path
                    })

        sprite_collection = {
            'character_id': character_id,
            'sprite_count': len(sprites_list),
            'animations': list(frames.keys()),
            'sprites': sprites_list,
            'frame_width': character_metadata.get('frame_width', 64),
            'frame_height': character_metadata.get('frame_height', 64),
            'pixels_per_unit': self.default_pixels_per_unit
        }

        collection_path = os.path.join(output_dir, f'{character_id}_sprite_collection.json')
        with open(collection_path, 'w') as f:
            json.dump(sprite_collection, f, indent=2)

        return {
            'success': True,
            'character_id': character_id,
            'output_dir': output_dir,
            'sprite_count': len(sprites_list),
            'collection_path': collection_path
        }

    def package_for_unity(self, export_dir: str, output_package_path: str) -> Dict:
        if not os.path.exists(export_dir):
            return {'error': f'Export directory not found: {export_dir}', 'success': False}

        with zipfile.ZipFile(output_package_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(export_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, export_dir)
                    zipf.write(file_path, arcname)

        return {
            'success': True,
            'package_path': output_package_path,
            'files_included': len([
                f for f in os.listdir(export_dir)
                if os.path.isfile(os.path.join(export_dir, f))
            ])
        }

    def create_sprite_import_settings(self, sprite_data: Dict) -> Dict:
        return {
            'texture_type': 'Sprite',
            'sprite_mode': sprite_data.get('sprite_mode', 'Single'),
            'pixels_per_unit': sprite_data.get('pixels_per_unit', self.default_pixels_per_unit),
            'filter_mode': sprite_data.get('filter_mode', self.default_filter_mode),
            'compression': sprite_data.get('compression', self.default_compression),
            'max_size': sprite_data.get('max_size', 2048),
            'generate_physics': sprite_data.get('generate_physics', False)
        }

    def export_sprite_atlas_config(self, sprites: List[str], atlas_name: str, output_dir: str) -> Dict:
        os.makedirs(output_dir, exist_ok=True)

        atlas_config = {
            'atlas_name': atlas_name,
            'sprites': [os.path.basename(s) for s in sprites],
            'settings': {
                'filter_mode': self.default_filter_mode,
                'compression': self.default_compression,
                'max_size': 2048,
                'allow_rotation': False,
                'tight_padding': 2
            }
        }

        config_path = os.path.join(output_dir, f'{atlas_name}_atlas_config.json')
        with open(config_path, 'w') as f:
            json.dump(atlas_config, f, indent=2)

        return {
            'success': True,
            'atlas_name': atlas_name,
            'config_path': config_path,
            'sprite_count': len(sprites)
        }

    def generate_unity_prefab_data(self, sprite_path: str, component_config: Dict) -> Dict:
        prefab_data = {
            'sprite_path': sprite_path,
            'components': {
                'SpriteRenderer': {
                    'sprite': os.path.basename(sprite_path),
                    'color': component_config.get('color', [1, 1, 1, 1]),
                    'flip': component_config.get('flip', [False, False, False]),
                    'sorting_order': component_config.get('sorting_order', 0)
                },
                'Animator': component_config.get('animator', {})
            },
            'transform': {
                'position': component_config.get('position', [0, 0, 0]),
                'rotation': component_config.get('rotation', [0, 0, 0]),
                'scale': component_config.get('scale', [1, 1, 1])
            }
        }

        return prefab_data

    def get_timestamp(self) -> str:
        from datetime import datetime
        return datetime.now().isoformat()

    def export_sprite_slices_config(self, spritesheet_path: str, frame_width: int, frame_height: int, output_dir: str) -> Dict:
        if not os.path.exists(spritesheet_path):
            return {'error': 'Spritesheet not found', 'success': False}

        img = Image.open(spritesheet_path)

        cols = img.width // frame_width
        rows = img.height // frame_height

        slices = []
        for row in range(rows):
            for col in range(cols):
                x = col * frame_width
                y = row * frame_height
                slices.append({
                    'name': f'frame_{row}_{col}',
                    'x': x,
                    'y': y,
                    'width': frame_width,
                    'height': frame_height
                })

        os.makedirs(output_dir, exist_ok=True)

        slice_config = {
            'spritesheet': os.path.basename(spritesheet_path),
            'frame_width': frame_width,
            'frame_height': frame_height,
            'columns': cols,
            'rows': rows,
            'total_frames': len(slices),
            'slices': slices
        }

        config_path = os.path.join(output_dir, 'sprite_slices_config.json')
        with open(config_path, 'w') as f:
            json.dump(slice_config, f, indent=2)

        return {
            'success': True,
            'config_path': config_path,
            'total_slices': len(slices),
            'columns': cols,
            'rows': rows
        }