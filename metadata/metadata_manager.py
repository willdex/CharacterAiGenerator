import json
import os
from datetime import datetime
from typing import Dict, List, Optional, Any


class MetadataManager:
    def __init__(self, metadata_dir: str):
        self.metadata_dir = metadata_dir
        self.schema_path = os.path.join(metadata_dir, 'sprite_schema.json')
        self.schema = self._load_schema()
        self.cache = {}

    def _load_schema(self) -> Dict:
        if os.path.exists(self.schema_path):
            with open(self.schema_path, 'r') as f:
                return json.load(f)
        return {}

    def load_metadata(self, sprite_id: str) -> Optional[Dict]:
        meta_path = os.path.join(self.metadata_dir, f'{sprite_id}.json')
        if os.path.exists(meta_path):
            with open(meta_path, 'r') as f:
                return json.load(f)
        return None

    def save_metadata(self, sprite_id: str, metadata: Dict) -> bool:
        meta_path = os.path.join(self.metadata_dir, f'{sprite_id}.json')
        try:
            metadata['modified_date'] = datetime.now().isoformat()
            with open(meta_path, 'w') as f:
                json.dump(metadata, f, indent=2)
            return True
        except Exception as e:
            print(f"Error saving metadata: {e}")
            return False

    def create_metadata(self, sprite_id: str, sprite_data: Dict) -> Dict:
        metadata = {
            'id': sprite_id,
            'name': sprite_data.get('name', sprite_id),
            'type': 'sprite',
            'category': sprite_data.get('category', 'unknown'),
            'style': sprite_data.get('style', 'rpg'),
            'resolution': sprite_data.get('resolution', 64),
            'animation': sprite_data.get('animation', 'idle'),
            'direction': sprite_data.get('direction', 'front'),
            'palette': sprite_data.get('palette', 'earthy'),
            'outline': sprite_data.get('outline', {
                'color': '#1a1a1a',
                'thickness': 1,
                'style': 'soft'
            }),
            'colors': sprite_data.get('colors', {
                'primary': [],
                'secondary': [],
                'skin': [],
                'hair': [],
                'outline': ['#1a1a1a']
            }),
            'dimensions': sprite_data.get('dimensions', {
                'width': 64,
                'height': 64,
                'baseline_offset': 0,
                'anchor_x': 32,
                'anchor_y': 56
            }),
            'compatibility': sprite_data.get('compatibility', {
                'outfits': [],
                'heads': [],
                'boots': []
            }),
            'frames': sprite_data.get('frames', 1),
            'created_date': datetime.now().isoformat(),
            'modified_date': datetime.now().isoformat(),
            'source': sprite_data.get('source', ''),
            'tags': sprite_data.get('tags', []),
            'validation': {
                'consistent': False,
                'outline_valid': False,
                'palette_valid': False,
                'silhouette_valid': False
            }
        }
        return metadata

    def validate_metadata(self, metadata: Dict) -> tuple[bool, List[str]]:
        errors = []

        required_fields = ['id', 'name', 'category', 'resolution']
        for field in required_fields:
            if field not in metadata or not metadata[field]:
                errors.append(f"Missing required field: {field}")

        if 'resolution' in metadata:
            if not isinstance(metadata['resolution'], int) or metadata['resolution'] <= 0:
                errors.append("Resolution must be a positive integer")

        valid_categories = ['head', 'torso', 'legs', 'hair', 'boots', 'outfit', 'weapon', 'full_body']
        if metadata.get('category') not in valid_categories:
            errors.append(f"Invalid category. Must be one of: {valid_categories}")

        valid_animations = ['idle', 'walk', 'run', 'attack', 'jump', 'hurt', 'death']
        if metadata.get('animation') not in valid_animations:
            errors.append(f"Invalid animation. Must be one of: {valid_animations}")

        valid_directions = ['front', 'back', 'left', 'right']
        if metadata.get('direction') not in valid_directions:
            errors.append(f"Invalid direction. Must be one of: {valid_directions}")

        return len(errors) == 0, errors

    def get_all_metadata(self) -> List[Dict]:
        all_metadata = []
        if not os.path.exists(self.metadata_dir):
            return all_metadata

        for filename in os.listdir(self.metadata_dir):
            if filename.endswith('.json') and filename != 'sprite_schema.json':
                sprite_id = filename.replace('.json', '')
                meta = self.load_metadata(sprite_id)
                if meta:
                    all_metadata.append(meta)

        return all_metadata

    def search_by_category(self, category: str) -> List[Dict]:
        all_meta = self.get_all_metadata()
        return [m for m in all_meta if m.get('category') == category]

    def search_by_style(self, style: str) -> List[Dict]:
        all_meta = self.get_all_metadata()
        return [m for m in all_meta if m.get('style') == style]

    def search_by_tags(self, tags: List[str]) -> List[Dict]:
        all_meta = self.get_all_metadata()
        results = []
        for meta in all_meta:
            meta_tags = meta.get('tags', [])
            if any(tag in meta_tags for tag in tags):
                results.append(meta)
        return results

    def update_validation_status(self, sprite_id: str, validation_type: str, status: bool) -> bool:
        metadata = self.load_metadata(sprite_id)
        if not metadata:
            return False

        if 'validation' not in metadata:
            metadata['validation'] = {}

        validation_mapping = {
            'consistent': 'consistent',
            'outline': 'outline_valid',
            'palette': 'palette_valid',
            'silhouette': 'silhouette_valid'
        }

        field = validation_mapping.get(validation_type, validation_type)
        metadata['validation'][field] = status

        return self.save_metadata(sprite_id, metadata)

    def export_for_unity(self, sprite_id: str) -> Dict:
        metadata = self.load_metadata(sprite_id)
        if not metadata:
            return {}

        return {
            'name': metadata.get('name', sprite_id),
            'category': metadata.get('category', 'unknown'),
            'animation': metadata.get('animation', 'idle'),
            'direction': metadata.get('direction', 'front'),
            'resolution': metadata.get('resolution', 64),
            'tags': metadata.get('tags', []),
            'palette': metadata.get('palette', 'earthy')
        }

    def generate_sprite_id(self, category: str, style: str, sequence: int = None) -> str:
        if sequence is None:
            existing = self.search_by_category(category)
            sequence = len(existing) + 1

        timestamp = datetime.now().strftime('%Y%m%d')
        return f"{category}_{style}_{timestamp}_{sequence:03d}"