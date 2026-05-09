import os
import numpy as np
from PIL import Image
import imagehash
from typing import Dict, List, Tuple, Optional
from collections import defaultdict


class SpriteHasher:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.hash_size = self.config.get('hash_size', 8)
        self.similarity_threshold = self.config.get('similarity_threshold', 5)

    def compute_perceptual_hash(self, image_path: str) -> Optional[str]:
        if not os.path.exists(image_path):
            return None

        try:
            img = Image.open(image_path).convert('RGBA')
            return str(imagehash.phash(img, hash_size=self.hash_size))
        except Exception as e:
            print(f"Error computing hash for {image_path}: {e}")
            return None

    def compute_average_hash(self, image_path: str) -> Optional[str]:
        if not os.path.exists(image_path):
            return None

        try:
            img = Image.open(image_path).convert('L').resize((8, 8), Image.ANTIALIAS)
            pixels = np.array(img).flatten()
            avg = pixels.mean()
            bits = (pixels > avg).astype(int)
            return ''.join(str(b) for b in bits)
        except Exception as e:
            print(f"Error computing average hash for {image_path}: {e}")
            return None

    def compute_difference_hash(self, image_path: str) -> Optional[str]:
        if not os.path.exists(image_path):
            return None

        try:
            img = Image.open(image_path).convert('L').resize((9, 8), Image.ANTIALIAS)
            pixels = np.array(img)
            diff = pixels[:, 1:] > pixels[:, :-1]
            return ''.join(['1' if d else '0' for row in diff for d in row])
        except Exception as e:
            print(f"Error computing difference hash for {image_path}: {e}")
            return None

    def hamming_distance(self, hash1: str, hash2: str) -> int:
        if len(hash1) != len(hash2):
            return max(len(hash1), len(hash2))

        return sum(c1 != c2 for c1, c2 in zip(hash1, hash2))

    def find_duplicates(self, image_paths: List[str]) -> Dict:
        hashes = {}

        for path in image_paths:
            h = self.compute_perceptual_hash(path)
            if h:
                hashes[path] = h

        duplicates = defaultdict(list)

        paths = list(hashes.keys())
        for i in range(len(paths)):
            for j in range(i + 1, len(paths)):
                dist = self.hamming_distance(hashes[paths[i]], hashes[paths[j]])
                if dist <= self.similarity_threshold:
                    duplicates[paths[i]].append({'path': paths[j], 'distance': dist})

        return {
            'duplicate_groups': dict(duplicates),
            'total_checked': len(paths),
            'duplicates_found': sum(len(v) for v in duplicates.values()) // 2
        }

    def find_similar_pairs(self, image_paths: List[str], threshold: int = 10) -> List[Tuple[str, str, int]]:
        similar_pairs = []

        hashes = {}
        for path in image_paths:
            h = self.compute_perceptual_hash(path)
            if h:
                hashes[path] = h

        paths = list(hashes.keys())
        for i in range(len(paths)):
            for j in range(i + 1, len(paths)):
                dist = self.hamming_distance(hashes[paths[i]], hashes[paths[j]])
                if dist <= threshold:
                    similar_pairs.append((paths[i], paths[j], dist))

        similar_pairs.sort(key=lambda x: x[2])
        return similar_pairs

    def detect_corrupted_sprites(self, image_paths: List[str]) -> List[Dict]:
        corrupted = []

        for path in image_paths:
            try:
                img = Image.open(path)
                arr = np.array(img)

                if arr.size == 0:
                    corrupted.append({'path': path, 'reason': 'Empty array'})
                    continue

                if len(arr.shape) < 2:
                    corrupted.append({'path': path, 'reason': 'Invalid dimensions'})
                    continue

                alpha = arr[:, :, 3] if arr.shape[2] >= 4 else None
                if alpha is not None:
                    if np.sum(alpha > 0) < 10:
                        corrupted.append({'path': path, 'reason': 'Too few visible pixels'})

            except Exception as e:
                corrupted.append({'path': path, 'reason': str(e)})

        return corrupted

    def group_similar_sprites(self, image_paths: List[str], threshold: int = 5) -> List[List[str]]:
        hashes = {}
        for path in image_paths:
            h = self.compute_perceptual_hash(path)
            if h:
                hashes[path] = h

        groups = []
        assigned = set()

        paths = list(hashes.keys())
        for i, path in enumerate(paths):
            if path in assigned:
                continue

            group = [path]
            assigned.add(path)

            for j, other_path in enumerate(paths):
                if other_path in assigned:
                    continue

                dist = self.hamming_distance(hashes[path], hashes[other_path])
                if dist <= threshold:
                    group.append(other_path)
                    assigned.add(other_path)

            groups.append(group)

        return groups

    def compute_sprite_signature(self, image_path: str) -> Optional[Dict]:
        if not os.path.exists(image_path):
            return None

        try:
            img = Image.open(image_path).convert('RGBA')
            arr = np.array(img)

            phash = self.compute_perceptual_hash(image_path)
            avghash = self.compute_average_hash(image_path)
            dhash = self.compute_difference_hash(image_path)

            alpha = arr[:, :, 3]
            mask = alpha > 127

            rows = np.any(mask, axis=1)
            cols = np.any(mask, axis=0)

            if not np.any(rows) or not np.any(cols):
                return None

            bbox = {
                'y_min': int(np.where(rows)[0].min()),
                'y_max': int(np.where(rows)[0].max()),
                'x_min': int(np.where(cols)[0].min()),
                'x_max': int(np.where(cols)[0].max())
            }

            bbox['width'] = bbox['x_max'] - bbox['x_min'] + 1
            bbox['height'] = bbox['y_max'] - bbox['y_min'] + 1

            solid_pixels = np.sum(mask)
            total_pixels = mask.size
            solid_ratio = solid_pixels / total_pixels

            return {
                'path': image_path,
                'phash': phash,
                'avghash': avghash,
                'dhash': dhash,
                'width': img.width,
                'height': img.height,
                'bbox': bbox,
                'solid_ratio': float(solid_ratio)
            }

        except Exception as e:
            print(f"Error computing signature for {image_path}: {e}")
            return None

    def compare_sprites(self, path1: str, path2: str) -> Dict:
        sig1 = self.compute_sprite_signature(path1)
        sig2 = self.compute_sprite_signature(path2)

        if sig1 is None or sig2 is None:
            return {'error': 'Could not compute signatures'}

        phash_dist = self.hamming_distance(sig1['phash'], sig2['phash']) if sig1['phash'] and sig2['phash'] else -1

        return {
            'path1': path1,
            'path2': path2,
            'hash_distance': phash_dist,
            'same_dimensions': sig1['width'] == sig2['width'] and sig1['height'] == sig2['height'],
            'bbox1': sig1['bbox'],
            'bbox2': sig2['bbox'],
            'solid_ratio1': sig1['solid_ratio'],
            'solid_ratio2': sig2['solid_ratio'],
            'similarity_score': max(0, 1 - phash_dist / 64) if phash_dist >= 0 else 0
        }