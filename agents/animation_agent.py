import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np


class AnimationAgent:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.standard_frame_counts = {
            'idle': 4,
            'walk': 6,
            'run': 8,
            'attack': 4,
            'jump': 4,
            'hurt': 3,
            'death': 4
        }
        self.animation_phases = {
            'walk': ['stance', 'contact', 'recoil', 'passive'],
            'run': ['stance', 'contact', 'recoil', 'passive', 'follow', 'lift'],
            'attack': ['windup', 'strike', 'follow', 'recovery']
        }

    def build_animation(self, frames: List[str], animation_type: str, direction: str) -> Dict:
        if len(frames) < 2:
            return {'error': 'Need at least 2 frames for animation'}

        animation_data = {
            'type': animation_type,
            'direction': direction,
            'frames': frames,
            'frame_count': len(frames),
            'expected_frames': self.standard_frame_counts.get(animation_type, len(frames)),
            'phases': self.animation_phases.get(animation_type, []),
            'fps': 8,
            'loop': True,
            'metadata': {}
        }

        animation_data['metadata'] = self.analyze_animation(frames, animation_type)

        return animation_data

    def analyze_animation(self, frames: List[str], animation_type: str) -> Dict:
        metadata = {
            'total_frames': len(frames),
            'frame_data': [],
            'motion_vector': self.calculate_motion_vector(frames, animation_type),
            'cycle_complete': self.check_animation_cycle(frames, animation_type)
        }

        for i, frame_path in enumerate(frames):
            if os.path.exists(frame_path):
                img = Image.open(frame_path)
                frame_info = {
                    'index': i,
                    'path': frame_path,
                    'width': img.width,
                    'height': img.height,
                    'center': (img.width // 2, img.height // 2)
                }
                metadata['frame_data'].append(frame_info)

        return metadata

    def calculate_motion_vector(self, frames: List[str], animation_type: str) -> Dict:
        if len(frames) < 2:
            return {'x': 0, 'y': 0, 'magnitude': 0}

        centers = []
        for path in frames:
            if os.path.exists(path):
                img = Image.open(path)
                arr = np.array(img)
                alpha = arr[:, :, 3] if arr.shape[2] >= 4 else None

                if alpha is not None:
                    rows = np.any(alpha > 0, axis=1)
                    cols = np.any(alpha > 0, axis=0)

                    if np.any(rows) and np.any(cols):
                        center_y = np.where(rows)[0].mean()
                        center_x = np.where(cols)[0].mean()
                        centers.append((center_x, center_y))

        if len(centers) < 2:
            return {'x': 0, 'y': 0, 'magnitude': 0}

        first = centers[0]
        last = centers[-1]

        dx = last[0] - first[0]
        dy = last[1] - first[1]
        magnitude = np.sqrt(dx**2 + dy**2)

        return {'x': float(dx), 'y': float(dy), 'magnitude': float(magnitude)}

    def check_animation_cycle(self, frames: List[str], animation_type: str) -> bool:
        if len(frames) < 4:
            return False

        first_img = Image.open(frames[0]) if os.path.exists(frames[0]) else None
        last_img = Image.open(frames[-1]) if os.path.exists(frames[-1]) else None

        if first_img is None or last_img is None:
            return False

        first_arr = np.array(first_img.convert('RGBA'))
        last_arr = np.array(last_img.convert('RGBA'))

        if first_arr.shape != last_arr.shape:
            return False

        diff = np.sum(np.abs(first_arr.astype(float) - last_arr.astype(float)))
        threshold = first_arr.size * 10

        return diff < threshold

    def validate_animation(self, animation_data: Dict) -> Tuple[bool, List[str]]:
        errors = []

        required_fields = ['type', 'direction', 'frames']
        for field in required_fields:
            if field not in animation_data:
                errors.append(f"Missing required field: {field}")

        if 'frames' in animation_data and len(animation_data['frames']) < 2:
            errors.append("Animation needs at least 2 frames")

        expected = animation_data.get('expected_frames', 0)
        actual = animation_data.get('frame_count', 0)
        if expected > 0 and abs(expected - actual) > 2:
            errors.append(f"Frame count mismatch: expected ~{expected}, got {actual}")

        return len(errors) == 0, errors

    def create_spritesheet(self, frames: List[str], output_path: str, frame_width: int, frame_height: int) -> bool:
        if not frames:
            return False

        valid_frames = [f for f in frames if os.path.exists(f)]

        if not valid_frames:
            return False

        first_img = Image.open(valid_frames[0])
        spritesheet_width = len(valid_frames) * frame_width

        spritesheet = Image.new('RGBA', (spritesheet_width, frame_height), (0, 0, 0, 0))

        for i, frame_path in enumerate(valid_frames):
            img = Image.open(frame_path)

            if img.width != frame_width or img.height != frame_height:
                img = img.resize((frame_width, frame_height), Image.NEAREST)

            x = i * frame_width
            spritesheet.paste(img, (x, 0))

        spritesheet.save(output_path)
        return True

    def generate_animation_metadata(self, animation_data: Dict) -> Dict:
        return {
            'name': f"{animation_data['type']}_{animation_data['direction']}",
            'type': animation_data['type'],
            'direction': animation_data['direction'],
            'frame_count': animation_data['frame_count'],
            'fps': animation_data.get('fps', 8),
            'loop': animation_data.get('loop', True),
            'phases': animation_data.get('phases', []),
            'motion_vector': animation_data.get('metadata', {}).get('motion_vector', {'x': 0, 'y': 0}),
            'cycle_complete': animation_data.get('metadata', {}).get('cycle_complete', False)
        }

    def split_spritesheet_to_frames(self, spritesheet_path: str, frame_width: int, frame_height: int, output_dir: str) -> List[str]:
        if not os.path.exists(spritesheet_path):
            return []

        spritesheet = Image.open(spritesheet_path)
        width = spritesheet.width
        frame_count = width // frame_width

        os.makedirs(output_dir, exist_ok=True)

        frames = []
        for i in range(frame_count):
            x = i * frame_width
            frame = spritesheet.crop((x, 0, x + frame_width, frame_height))

            output_path = os.path.join(output_dir, f'frame_{i:03d}.png')
            frame.save(output_path)
            frames.append(output_path)

        return frames

    def get_animation_recommendations(self, animation_data: Dict) -> List[str]:
        recommendations = []

        frame_count = animation_data.get('frame_count', 0)
        expected = animation_data.get('expected_frames', 0)

        if abs(frame_count - expected) > 2:
            recommendations.append(f"Consider using {expected} frames for proper {animation_data['type']} animation")

        cycle_complete = animation_data.get('metadata', {}).get('cycle_complete', False)
        if not cycle_complete:
            recommendations.append("Animation may not loop smoothly - first and last frames are significantly different")

        motion = animation_data.get('metadata', {}).get('motion_vector', {'magnitude': 0})
        if motion.get('magnitude', 0) > 20:
            recommendations.append("Large motion detected - ensure character stays within sprite bounds")

        return recommendations

    def build_directional_animation_set(self, base_frames: Dict[str, List[str]], animation_type: str) -> Dict:
        directions = ['front', 'back', 'left', 'right']
        animations = {}

        for direction in directions:
            key = f"{animation_type}_{direction}"
            frames = base_frames.get(direction, [])

            if frames:
                animations[key] = self.build_animation(frames, animation_type, direction)

        return animations

    def export_for_unity(self, animation_data: Dict, output_dir: str) -> Dict:
        export_info = {
            'name': f"{animation_data['type']}_{animation_data['direction']}",
            'frame_count': animation_data['frame_count'],
            'fps': animation_data.get('fps', 8),
            'loop': animation_data.get('loop', True),
            'frames': []
        }

        os.makedirs(output_dir, exist_ok=True)

        for i, frame_path in enumerate(animation_data.get('frames', [])):
            if os.path.exists(frame_path):
                export_info['frames'].append({
                    'index': i,
                    'path': frame_path
                })

        metadata_path = os.path.join(output_dir, f"{export_info['name']}_anim.json")
        import json
        with open(metadata_path, 'w') as f:
            json.dump(export_info, f, indent=2)

        return export_info