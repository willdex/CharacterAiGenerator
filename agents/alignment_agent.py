import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np


class AlignmentAgent:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.alignment_threshold = self.config.get('alignment_threshold', 2.0)
        self.default_frame_width = self.config.get('default_frame_width', 64)
        self.default_frame_height = self.config.get('default_frame_height', 64)

    def align_sprites(self, frame_paths: List[str], alignment_type: str = 'center') -> List[str]:
        if alignment_type == 'center':
            return self.align_to_center(frame_paths)
        elif alignment_type == 'bottom':
            return self.align_to_bottom(frame_paths)
        elif alignment_type == 'top':
            return self.align_to_top(frame_paths)
        elif alignment_type == 'baseline':
            return self.align_to_baseline(frame_paths)
        else:
            return frame_paths

    def align_to_center(self, frame_paths: List[str]) -> List[str]:
        aligned = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path).convert('RGBA')
                arr = np.array(img)

                alpha = arr[:, :, 3]
                mask = alpha > 127

                if not np.any(mask):
                    aligned.append(path)
                    continue

                rows = np.any(mask, axis=1)
                cols = np.any(mask, axis=0)

                y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
                x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

                content_height = y_max - y_min + 1
                content_width = x_max - x_min + 1

                sprite_center_y = (y_min + y_max) // 2
                sprite_center_x = (x_min + x_max) // 2

                target_center_y = self.default_frame_height // 2
                target_center_x = self.default_frame_width // 2

                offset_x = target_center_x - sprite_center_x
                offset_y = target_center_y - sprite_center_y

                aligned_path = self.apply_offset(path, offset_x, offset_y)
                aligned.append(aligned_path)
            else:
                aligned.append(path)

        return aligned

    def align_to_bottom(self, frame_paths: List[str]) -> List[str]:
        aligned = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path).convert('RGBA')
                arr = np.array(img)

                alpha = arr[:, :, 3]
                mask = alpha > 127

                if not np.any(mask):
                    aligned.append(path)
                    continue

                rows = np.any(mask, axis=1)
                y_min = np.where(rows)[0].min()
                y_max = np.where(rows)[0].max()

                sprite_bottom = y_max
                target_bottom = self.default_frame_height - 1

                offset_y = target_bottom - sprite_bottom
                offset_x = 0

                aligned_path = self.apply_offset(path, offset_x, offset_y)
                aligned.append(aligned_path)
            else:
                aligned.append(path)

        return aligned

    def align_to_top(self, frame_paths: List[str]) -> List[str]:
        aligned = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path).convert('RGBA')
                arr = np.array(img)

                alpha = arr[:, :, 3]
                mask = alpha > 127

                if not np.any(mask):
                    aligned.append(path)
                    continue

                rows = np.any(mask, axis=1)
                y_min = np.where(rows)[0].min()

                offset_y = -y_min
                offset_x = 0

                aligned_path = self.apply_offset(path, offset_x, offset_y)
                aligned.append(aligned_path)
            else:
                aligned.append(path)

        return aligned

    def align_to_baseline(self, frame_paths: List[str]) -> List[str]:
        aligned = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path).convert('RGBA')
                arr = np.array(img)

                alpha = arr[:, :, 3]
                mask = alpha > 127

                if not np.any(mask):
                    aligned.append(path)
                    continue

                baseline_y = self.find_baseline(arr, mask)

                target_baseline = self.default_frame_height - 5

                offset_y = target_baseline - baseline_y
                offset_x = 0

                aligned_path = self.apply_offset(path, offset_x, offset_y)
                aligned.append(aligned_path)
            else:
                aligned.append(path)

        return aligned

    def find_baseline(self, arr: np.ndarray, mask: np.ndarray) -> int:
        rows = np.any(mask, axis=1)
        if not np.any(rows):
            return self.default_frame_height // 2

        y_max = np.where(rows)[0].max()

        for y in range(y_max, max(0, y_max - 20), -1):
            row_mask = mask[y, :]
            if np.sum(row_mask) > 0:
                return y

        return y_max

    def apply_offset(self, image_path: str, offset_x: int, offset_y: int) -> str:
        img = Image.open(image_path).convert('RGBA')

        new_img = Image.new('RGBA', (self.default_frame_width, self.default_frame_height), (0, 0, 0, 0))

        x = self.default_frame_width // 2 + offset_x - img.width // 2
        y = self.default_frame_height // 2 + offset_y - img.height // 2

        x = max(0, min(x, self.default_frame_width - img.width))
        y = max(0, min(y, self.default_frame_height - img.height))

        new_img.paste(img, (x, y), img)

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        aligned_dir = os.path.join(dir_name, 'aligned')
        os.makedirs(aligned_dir, exist_ok=True)

        output_path = os.path.join(aligned_dir, f'{base_name}_aligned.png')
        new_img.save(output_path)

        return output_path

    def calculate_alignment_offset(self, frame1_path: str, frame2_path: str) -> Tuple[int, int]:
        center1 = self.get_sprite_center(frame1_path)
        center2 = self.get_sprite_center(frame2_path)

        if center1 is None or center2 is None:
            return 0, 0

        return center2[0] - center1[0], center2[1] - center1[1]

    def get_sprite_center(self, image_path: str) -> Optional[Tuple[int, int]]:
        if not os.path.exists(image_path):
            return None

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        if not np.any(mask):
            return None

        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        return ((x_min + x_max) // 2, (y_min + y_max) // 2)

    def validate_alignment(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        errors = []

        if len(frame_paths) < 2:
            return True, [], {'message': 'Need at least 2 frames for alignment validation'}

        centers = []
        for path in frame_paths:
            center = self.get_sprite_center(path)
            if center:
                centers.append(center)

        if len(centers) < 2:
            return False, ['Could not determine centers for alignment check'], {}

        ref_x = sum(c[0] for c in centers) / len(centers)
        ref_y = sum(c[1] for c in centers) / len(centers)

        deviations = []
        for center in centers:
            dev_x = abs(center[0] - ref_x)
            dev_y = abs(center[1] - ref_y)
            deviations.append((dev_x, dev_y))

        max_deviation = max(max(d[0], d[1]) for d in deviations)

        if max_deviation > self.alignment_threshold:
            errors.append(f"Alignment deviation too high: {max_deviation:.2f}px (threshold: {self.alignment_threshold}px)")

        worst_idx = -1
        worst_dev = 0
        for i, dev in enumerate(deviations):
            dev_mag = max(dev[0], dev[1])
            if dev_mag > worst_dev:
                worst_dev = dev_mag
                worst_idx = i

        result = {
            'avg_center': (ref_x, ref_y),
            'centers': centers,
            'deviations': deviations,
            'max_deviation': max_deviation,
            'worst_frame': worst_idx,
            'threshold': self.alignment_threshold
        }

        return len(errors) == 0, errors, result

    def auto_align_animation(self, frame_paths: List[str], output_dir: str) -> List[str]:
        os.makedirs(output_dir, exist_ok=True)

        centers = []
        for path in frame_paths:
            center = self.get_sprite_center(path)
            if center:
                centers.append(center)

        if not centers:
            return frame_paths

        ref_x = sum(c[0] for c in centers) / len(centers)
        ref_y = sum(c[1] for c in centers) / len(centers)

        aligned_paths = []
        for i, path in enumerate(frame_paths):
            center = centers[i] if i < len(centers) else None
            if center is None:
                aligned_paths.append(path)
                continue

            offset_x = int(ref_x - center[0])
            offset_y = int(ref_y - center[1])

            if abs(offset_x) > 0 or abs(offset_y) > 0:
                aligned = self.apply_offset(path, offset_x, offset_y)
                aligned_paths.append(aligned)
            else:
                aligned_paths.append(path)

        return aligned_paths

    def get_alignment_report(self, frame_paths: List[str]) -> Dict:
        valid, errors, data = self.validate_alignment(frame_paths)

        report = {
            'frame_count': len(frame_paths),
            'valid': valid,
            'errors': errors,
            'data': data,
            'recommendations': []
        }

        if not valid:
            if data.get('max_deviation', 0) > self.alignment_threshold:
                worst = data.get('worst_frame', -1)
                if worst >= 0 and worst < len(frame_paths):
                    report['recommendations'].append(f"Frame {worst} has poor alignment - consider re-aligning")
                report['recommendations'].append("Use align_sprites() to auto-correct alignment issues")

        return report