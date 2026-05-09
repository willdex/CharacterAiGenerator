import os
import json
from typing import Dict, List, Optional, Tuple
from PIL import Image
import numpy as np
from datetime import datetime
from collections import defaultdict


class AssetIndexer:
    def __init__(self, assets_dir: str = None):
        self.assets_dir = assets_dir or 'assets'
        self.index_file = os.path.join(self.assets_dir, 'asset_index.json')
        self.index = self.load_index()

        self.categories = ['head', 'torso', 'legs', 'boots', 'hair', 'outfit', 'accessories', 'idle', 'walk', 'attack']
        self.directions = ['front', 'left', 'right', 'back']
        self.resolution = (64, 64)

    def load_index(self) -> Dict:
        if os.path.exists(self.index_file):
            with open(self.index_file, 'r') as f:
                return json.load(f)
        return {'version': 1, 'last_updated': None, 'assets': {}}

    def save_index(self):
        self.index['last_updated'] = datetime.now().isoformat()
        with open(self.index_file, 'w') as f:
            json.dump(self.index, f, indent=2)

    def scan_directory(self, base_path: str = None) -> Dict:
        base_path = base_path or self.assets_dir
        if not os.path.exists(base_path):
            return {'error': f'Directory not found: {base_path}'}

        results = {
            'scanned': 0,
            'indexed': 0,
            'errors': [],
            'categories': defaultdict(list)
        }

        for root, dirs, files in os.walk(base_path):
            if 'asset_index.json' in root:
                continue

            for file in files:
                if not file.lower().endswith(('.png', '.jpg', '.jpeg')):
                    continue

                file_path = os.path.join(root, file)
                results['scanned'] += 1

                try:
                    asset_info = self.process_asset(file_path)
                    if asset_info:
                        self.index['assets'][asset_info['id']] = asset_info

                        category = asset_info.get('category', 'unknown')
                        results['categories'][category].append(asset_info['id'])
                        results['indexed'] += 1
                except Exception as e:
                    results['errors'].append({'file': file_path, 'error': str(e)})

        self.save_index()
        results['total_indexed'] = len(self.index['assets'])
        return dict(results)

    def process_asset(self, file_path: str) -> Optional[Dict]:
        if not os.path.exists(file_path):
            return None

        img = Image.open(file_path)
        arr = np.array(img)

        rel_path = os.path.relpath(file_path, self.assets_dir)
        asset_id = rel_path.replace('\\', '/').replace('/', '_').replace('.png', '').replace('.jpg', '').replace('.jpeg', '')

        parts = rel_path.replace('\\', '/').split('/')

        category = 'unknown'
        if len(parts) >= 2:
            category = parts[0] if parts[0] in self.categories else 'uncategorized'
        elif len(parts) == 1:
            category = 'root'

        parsed = self.parse_filename(os.path.basename(file_path))

        info = {
            'id': asset_id,
            'path': rel_path,
            'filename': os.path.basename(file_path),
            'category': category,
            'width': img.width,
            'height': img.height,
            'resolution_matches': img.width == self.resolution[0] and img.height == self.resolution[1],
            'has_alpha': arr.shape[2] >= 4 if len(arr.shape) >= 3 else False,
            'animation_type': parsed.get('animation_type'),
            'direction': parsed.get('direction'),
            'frame_index': parsed.get('frame_index'),
            'variant': parsed.get('variant'),
            'metadata': self.extract_metadata(arr)
        }

        return info

    def parse_filename(self, filename: str) -> Dict:
        result = {
            'animation_type': None,
            'direction': None,
            'frame_index': None,
            'variant': None
        }

        name_without_ext = os.path.splitext(filename)[0].lower()

        for direction in self.directions:
            if direction in name_without_ext:
                result['direction'] = direction
                break

        for category in self.categories:
            if category in name_without_ext:
                result['animation_type'] = category
                break

        import re
        frame_match = re.search(r'[_\-]?f(\d+)[_\-]?|^(\d+)$', name_without_ext)
        if frame_match:
            frame_str = frame_match.group(1) or frame_match.group(2)
            result['frame_index'] = int(frame_str) if frame_str else None

        variant_match = re.search(r'[_\-]?(a|b|c|alt|var\d+)$', name_without_ext)
        if variant_match:
            result['variant'] = variant_match.group(1)

        return result

    def extract_metadata(self, arr: np.ndarray) -> Dict:
        metadata = {}

        if len(arr.shape) >= 3 and arr.shape[2] >= 4:
            alpha = arr[:, :, 3]
            mask = alpha > 127

            if np.any(mask):
                rows = np.any(mask, axis=1)
                cols = np.any(mask, axis=0)

                y_indices = np.where(rows)[0]
                x_indices = np.where(cols)[0]

                if len(y_indices) > 0 and len(x_indices) > 0:
                    metadata['bbox'] = {
                        'y_min': int(y_indices.min()),
                        'y_max': int(y_indices.max()),
                        'x_min': int(x_indices.min()),
                        'x_max': int(x_indices.max())
                    }
                    metadata['solid_pixels'] = int(np.sum(mask))
                    metadata['bbox_width'] = metadata['bbox']['x_max'] - metadata['bbox']['x_min'] + 1
                    metadata['bbox_height'] = metadata['bbox']['y_max'] - metadata['bbox']['y_min'] + 1
                    metadata['fill_ratio'] = float(metadata['solid_pixels'] / (arr.shape[0] * arr.shape[1]))

        return metadata

    def get_assets_by_category(self, category: str) -> List[Dict]:
        assets = []
        for asset_id, asset_info in self.index['assets'].items():
            if asset_info.get('category') == category:
                assets.append(asset_info)
        return assets

    def get_assets_by_animation(self, animation_type: str) -> List[Dict]:
        assets = []
        for asset_id, asset_info in self.index['assets'].items():
            if asset_info.get('animation_type') == animation_type:
                assets.append(asset_info)
        return assets

    def find_matching_parts(self, category: str, animation_type: str = None, direction: str = None, frame_index: int = None) -> List[Dict]:
        assets = self.get_assets_by_category(category)

        if animation_type:
            assets = [a for a in assets if a.get('animation_type') == animation_type]
        if direction:
            assets = [a for a in assets if a.get('direction') == direction]
        if frame_index is not None:
            assets = [a for a in assets if a.get('frame_index') == frame_index]

        return sorted(assets, key=lambda x: (x.get('frame_index', 0), x.get('variant', '')))

    def get_character_parts(self, character_id: str) -> Dict[str, List[Dict]]:
        parts = defaultdict(list)

        for asset_id, asset_info in self.index['assets'].items():
            if character_id in asset_info.get('path', ''):
                category = asset_info.get('category', 'unknown')
                parts[category].append(asset_info)

        return dict(parts)

    def detect_missing_parts(self, config: Dict) -> List[str]:
        missing = []

        character_id = config.get('character', 'unknown')
        animations = config.get('animations', {})
        parts_config = config.get('parts', {})

        for anim_name, anim_config in animations.items():
            expected_frames = anim_config.get('frames', 4)
            expected_dirs = ['front', 'left', 'right', 'back']

            for direction in expected_dirs:
                for frame_idx in range(expected_frames):
                    required_part = parts_config.get('head', 'head')
                    matching = self.find_matching_parts(
                        required_part, anim_name, direction, frame_idx
                    )

                    if not matching:
                        missing.append(f"{anim_name}_{direction}_f{frame_idx:02d} ({required_part})")

        return missing[:20]

    def generate_asset_report(self) -> Dict:
        report = {
            'total_assets': len(self.index['assets']),
            'last_updated': self.index.get('last_updated'),
            'categories': {},
            'resolution_stats': {'matching': 0, 'mismatching': 0},
            'alpha_stats': {'with_alpha': 0, 'without_alpha': 0}
        }

        for asset_id, asset_info in self.index['assets'].items():
            cat = asset_info.get('category', 'unknown')
            report['categories'][cat] = report['categories'].get(cat, 0) + 1

            if asset_info.get('resolution_matches'):
                report['resolution_stats']['matching'] += 1
            else:
                report['resolution_stats']['mismatching'] += 1

            if asset_info.get('has_alpha'):
                report['alpha_stats']['with_alpha'] += 1
            else:
                report['alpha_stats']['without_alpha'] += 1

        return report


class AssetRegistry:
    def __init__(self, assets_dir: str = None):
        self.assets_dir = assets_dir or 'assets'
        self.indexer = AssetIndexer(self.assets_dir)
        self.registry_file = os.path.join(self.assets_dir, 'registry.json')
        self.registry = self.load_registry()

    def load_registry(self) -> Dict:
        if os.path.exists(self.registry_file):
            with open(self.registry_file, 'r') as f:
                return json.load(f)
        return {'characters': {}, 'parts': {}, 'animations': {}}

    def save_registry(self):
        with open(self.registry_file, 'w') as f:
            json.dump(self.registry, f, indent=2)

    def register_character(self, character_id: str, config: Dict):
        self.registry['characters'][character_id] = {
            'config_path': f'configs/characters/{character_id}.json',
            'parts_dir': f'assets/parts/{character_id}',
            'animations': list(config.get('animations', {}).keys()),
            'registered_at': datetime.now().isoformat()
        }
        self.save_registry()

    def get_character_assets(self, character_id: str) -> List[str]:
        parts_dir = os.path.join(self.assets_dir, 'parts', character_id)
        if not os.path.exists(parts_dir):
            return []

        assets = []
        for root, dirs, files in os.walk(parts_dir):
            for f in files:
                if f.lower().endswith(('.png', '.jpg', '.jpeg')):
                    assets.append(os.path.join(root, f))

        return sorted(assets)

    def scan_and_index(self) -> Dict:
        self.indexer.scan_directory()

        for character_id in self.list_characters():
            config_path = os.path.join('configs', 'characters', f'{character_id}.json')
            if os.path.exists(config_path):
                with open(config_path, 'r') as f:
                    config = json.load(f)
                    self.register_character(character_id, config)

        return self.registry

    def list_characters(self) -> List[str]:
        parts_dir = os.path.join(self.assets_dir, 'parts')
        if not os.path.exists(parts_dir):
            return []

        characters = []
        for d in os.listdir(parts_dir):
            if os.path.isdir(os.path.join(parts_dir, d)):
                characters.append(d)

        return sorted(characters)

    def get_asset_stats(self) -> Dict:
        all_assets = self.indexer.index['assets']

        stats = {
            'total': len(all_assets),
            'by_category': defaultdict(int),
            'by_resolution': defaultdict(int),
            'characters_with_assets': 0
        }

        for asset_id, asset_info in all_assets.items():
            cat = asset_info.get('category', 'unknown')
            stats['by_category'][cat] += 1

            res = f"{asset_info.get('width')}x{asset_info.get('height')}"
            stats['by_resolution'][res] += 1

        characters = self.list_characters()
        for char in characters:
            if self.get_character_assets(char):
                stats['characters_with_assets'] += 1

        return dict(stats)


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Asset Indexer')
    parser.add_argument('command', choices=['scan', 'report', 'list', 'find'], help='Command')
    parser.add_argument('--path', help='Path to scan')
    parser.add_argument('--category', help='Filter by category')
    parser.add_argument('--character', help='Filter by character')

    args = parser.parse_args()

    indexer = AssetIndexer()
    registry = AssetRegistry()

    if args.command == 'scan':
        result = indexer.scan_directory(args.path)
        print(json.dumps(result, indent=2))

    elif args.command == 'report':
        result = indexer.generate_asset_report()
        print(json.dumps(result, indent=2))

    elif args.command == 'list':
        stats = registry.get_asset_stats()
        print(json.dumps(stats, indent=2))

    elif args.command == 'find':
        if args.character:
            parts = indexer.get_character_parts(args.character)
            print(json.dumps(parts, indent=2))
        elif args.category:
            assets = indexer.get_assets_by_category(args.category)
            print(json.dumps(assets, indent=2))
        else:
            print("Specify --character or --category")


if __name__ == '__main__':
    main()