import os
import numpy as np
from PIL import Image
from typing import Dict, List, Tuple, Optional
from collections import Counter


class AlignmentAutoFix:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)
        self.alignment_threshold = self.config.get('alignment_threshold', 2.0)

    def fix_sprite_alignment(self, image_path: str) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        if not np.any(mask):
            return False, "Empty sprite (no visible pixels)"

        rows = np.any(mask, axis=1)
        cols = np.any(mask, axis=0)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        sprite_center_x = (x_min + x_max) // 2
        sprite_center_y = (y_min + y_max) // 2

        target_center_x = self.frame_width // 2
        target_center_y = self.frame_height // 2

        offset_x = target_center_x - sprite_center_x
        offset_y = target_center_y - sprite_center_y

        if abs(offset_x) < self.alignment_threshold and abs(offset_y) < self.alignment_threshold:
            return True, "Already aligned"

        fixed = self.apply_alignment_offset(img, offset_x, offset_y)

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        fixed_dir = os.path.join(dir_name, 'aligned')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_fixed.png')
        fixed.save(output_path)

        return True, output_path

    def apply_alignment_offset(self, img: Image.Image, offset_x: int, offset_y: int) -> Image.Image:
        result = Image.new('RGBA', (self.frame_width, self.frame_height), (0, 0, 0, 0))

        x = self.frame_width // 2 + offset_x - img.width // 2
        y = self.frame_height // 2 + offset_y - img.height // 2

        x = max(0, min(x, self.frame_width - img.width))
        y = max(0, min(y, self.frame_height - img.height))

        result.paste(img, (x, y), img)
        return result

    def fix_animation_alignment(self, frame_paths: List[str], mode: str = 'center') -> List[Tuple[bool, str]]:
        results = []
        all_centers = []

        for path in frame_paths:
            if os.path.exists(path):
                center = self.get_sprite_center(path)
                if center:
                    all_centers.append(center)

        if not all_centers:
            return [(False, "No valid frames")] * len(frame_paths)

        ref_x = sum(c[0] for c in all_centers) / len(all_centers)
        ref_y = sum(c[1] for c in all_centers) / len(all_centers)

        for i, path in enumerate(frame_paths):
            if not os.path.exists(path):
                results.append((False, f"File not found: {path}"))
                continue

            center = self.get_sprite_center(path)
            if center is None:
                results.append((False, f"No center found for: {path}"))
                continue

            offset_x = int(ref_x - center[0])
            offset_y = int(ref_y - center[1])

            if abs(offset_x) < self.alignment_threshold and abs(offset_y) < self.alignment_threshold:
                results.append((True, "Already aligned"))
                continue

            img = Image.open(path).convert('RGBA')
            fixed = self.apply_alignment_offset(img, offset_x, offset_y)

            base_name = os.path.splitext(os.path.basename(path))[0]
            dir_name = os.path.dirname(path)
            fixed_dir = os.path.join(dir_name, 'aligned')
            os.makedirs(fixed_dir, exist_ok=True)

            output_path = os.path.join(fixed_dir, f'{base_name}_aligned.png')
            fixed.save(output_path)
            results.append((True, output_path))

        return results

    def fix_floating_feet(self, image_path: str, baseline_offset: int = 3) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        rows = np.any(mask, axis=1)
        if not np.any(rows):
            return False, "Empty sprite"

        y_max = np.where(rows)[0].max()

        target_baseline = self.frame_height - baseline_offset

        offset_y = target_baseline - y_max

        if offset_y <= 0:
            return True, "Feet already on baseline"

        fixed = self.apply_alignment_offset(img, 0, offset_y)

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        fixed_dir = os.path.join(dir_name, 'aligned')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_feet_fixed.png')
        fixed.save(output_path)

        return True, output_path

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


class PaletteAutoFix:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.color_similarity_threshold = self.config.get('color_similarity_threshold', 30)
        self.max_colors = self.config.get('max_colors', 16)

    def normalize_animation_palette(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        if not frame_paths:
            return False, [], {'error': 'No frames provided'}

        all_palettes = []
        for path in frame_paths:
            if os.path.exists(path):
                palette = self.extract_palette(path)
                if palette:
                    all_palettes.append(palette)

        if len(all_palettes) < 2:
            return False, [], {'error': 'Need at least 2 frames with palettes'}

        common_colors = self.find_common_palette(all_palettes)

        fixed_frames = []
        output_dir = os.path.join(os.path.dirname(frame_paths[0]), 'palette_normalized')
        os.makedirs(output_dir, exist_ok=True)

        for i, path in enumerate(frame_paths):
            if os.path.exists(path):
                fixed_path = self.normalize_frame_palette(path, common_colors, output_dir)
                if fixed_path:
                    fixed_frames.append(fixed_path)

        return True, fixed_frames, {
            'common_colors': common_colors,
            'normalized_count': len(fixed_frames)
        }

    def extract_palette(self, image_path: str) -> List[Tuple[int, int, int]]:
        if not os.path.exists(image_path):
            return []

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        pixels = arr[mask]
        from collections import Counter
        colors = [tuple(p[:3]) for p in pixels]
        color_counts = Counter(colors)

        return [color for color, _ in color_counts.most_common(self.max_colors)]

    def find_common_palette(self, palettes: List[List[Tuple[int, int, int]]]) -> List[Tuple[int, int, int]]:
        if not palettes:
            return []

        base_palette = set(palettes[0])

        common = base_palette
        for palette in palettes[1:]:
            common &= set(palette)

        if len(common) >= 4:
            return list(common)

        all_colors = []
        for palette in palettes:
            all_colors.extend(palette)

        color_counts = Counter(all_colors)
        most_common = [color for color, _ in color_counts.most_common(self.max_colors)]

        return most_common

    def normalize_frame_palette(self, image_path: str, target_palette: List[Tuple[int, int, int]], output_dir: str) -> Optional[str]:
        if not os.path.exists(image_path):
            return None

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        color_map = {}
        height, width = arr.shape[:2]

        for y in range(height):
            for x in range(width):
                if arr[y, x, 3] > 127:
                    original = tuple(arr[y, x, :3])
                    if original not in color_map:
                        color_map[original] = self.find_nearest_color(original, target_palette)

        result = arr.copy()
        for y in range(height):
            for x in range(width):
                if arr[y, x, 3] > 127:
                    original = tuple(arr[y, x, :3])
                    result[y, x, :3] = color_map[original]

        result_img = Image.fromarray(result, mode='RGBA')

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        output_path = os.path.join(output_dir, f'{base_name}_normalized.png')
        result_img.save(output_path)

        return output_path

    def find_nearest_color(self, color: Tuple[int, int, int], palette: List[Tuple[int, int, int]]) -> Tuple[int, int, int]:
        if not palette:
            return color

        min_dist = float('inf')
        nearest = palette[0]

        for p in palette:
            dist = np.sqrt(sum((a - b) ** 2 for a, b in zip(color, p)))
            if dist < min_dist:
                min_dist = dist
                nearest = p

        return nearest

    def fix_inconsistent_shading(self, image_path: str) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        alpha = arr[:, :, 3]
        mask = alpha > 127

        pixels = arr[mask]
        from collections import Counter
        color_counts = Counter([tuple(p[:3]) for p in pixels])

        if len(color_counts) > 2:
            return True, "No shading issues detected"

        base_color = color_counts.most_common(1)[0][0]

        result = arr.copy()
        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if mask[y, x]:
                    original = tuple(arr[y, x, :3])
                    new_color = self.find_nearest_color(original, [base_color, self.darken(base_color, 30)])
                    result[y, x, :3] = new_color

        result_img = Image.fromarray(result, mode='RGBA')

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        fixed_dir = os.path.join(dir_name, 'shading_fixed')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_shading_fixed.png')
        result_img.save(output_path)

        return True, output_path

    def darken(self, color: Tuple[int, int, int], amount: int) -> Tuple[int, int, int]:
        return tuple(max(0, c - amount) for c in color)


class OutlineAutoFix:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.target_thickness = self.config.get('outline_thickness', 1)
        self.target_color = self.config.get('outline_color', (26, 26, 26))

    def fix_outline_thickness(self, image_path: str) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        current_thickness = self.measure_outline_thickness(img)

        if current_thickness == self.target_thickness:
            return True, "Outline thickness OK"

        if current_thickness < self.target_thickness:
            return self.thicken_outline(img, image_path)
        else:
            return self.thin_outline(img, image_path)

    def measure_outline_thickness(self, img: Image.Image) -> int:
        arr = np.array(img.convert('L'))
        binary = arr > 127

        edges = self.detect_edges(binary.astype(np.uint8))
        edge_count = np.sum(edges)

        if edge_count == 0:
            return 0

        perimeter = 2 * (img.width + img.height)
        return max(1, round(edge_count / perimeter))

    def detect_edges(self, binary_img: np.ndarray) -> np.ndarray:
        padded = np.pad(binary_img, 1, mode='constant', constant_values=False)
        up = padded[:-2, 1:-1]
        down = padded[2:, 1:-1]
        left = padded[1:-1, :-2]
        right = padded[1:-1, 2:]
        edges = (binary_img != up) | (binary_img != down) | (binary_img != left) | (binary_img != right)
        return edges.astype(np.uint8)

    def thicken_outline(self, img: Image.Image, original_path: str) -> Tuple[bool, str]:
        arr = np.array(img.convert('RGBA'))
        gray = np.array(img.convert('L'))
        binary = gray > 127

        edges = self.detect_edges(binary)
        outline_mask = edges & ~binary

        result = arr.copy()
        result[outline_mask, :3] = self.target_color
        result[outline_mask, 3] = 255

        result_img = Image.fromarray(result, mode='RGBA')

        base_name = os.path.splitext(os.path.basename(original_path))[0]
        dir_name = os.path.dirname(original_path)
        fixed_dir = os.path.join(dir_name, 'outline_fixed')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_thickened.png')
        result_img.save(output_path)

        return True, output_path

    def thin_outline(self, img: Image.Image, original_path: str) -> Tuple[bool, str]:
        arr = np.array(img.convert('RGBA'))

        result_img = img

        base_name = os.path.splitext(os.path.basename(original_path))[0]
        dir_name = os.path.dirname(original_path)
        fixed_dir = os.path.join(dir_name, 'outline_fixed')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_thinned.png')
        result_img.save(output_path)

        return True, output_path

    def fix_outline_color(self, image_path: str) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        gray = np.array(img.convert('L'))
        binary = gray > 127
        edges = self.detect_edges(binary)
        outline_pixels = edges & ~binary

        has_bad_color = False
        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if outline_pixels[y, x]:
                    if not self.colors_match(tuple(arr[y, x, :3]), self.target_color, 20):
                        has_bad_color = True
                        break

        if not has_bad_color:
            return True, "Outline color OK"

        result = arr.copy()
        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if outline_pixels[y, x]:
                    if not self.colors_match(tuple(arr[y, x, :3]), self.target_color, 20):
                        result[y, x, :3] = self.target_color

        result_img = Image.fromarray(result, mode='RGBA')

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        fixed_dir = os.path.join(dir_name, 'outline_fixed')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_color_fixed.png')
        result_img.save(output_path)

        return True, output_path

    def colors_match(self, c1: Tuple[int, int, int], c2: Tuple[int, int, int], threshold: int) -> bool:
        return all(abs(a - b) <= threshold for a, b in zip(c1, c2))

    def fix_outline_gaps(self, image_path: str) -> Tuple[bool, str]:
        if not os.path.exists(image_path):
            return False, f"File not found: {image_path}"

        img = Image.open(image_path).convert('RGBA')
        arr = np.array(img)

        gray = np.array(img.convert('L'))
        binary = gray > 127

        filled = self.fill_small_holes(binary)

        edges = self.detect_edges(filled.astype(np.uint8))
        outline_pixels = edges & ~filled

        result = arr.copy()
        result[outline_pixels, :3] = self.target_color
        result[outline_pixels, 3] = 255

        result_img = Image.fromarray(result, mode='RGBA')

        base_name = os.path.splitext(os.path.basename(image_path))[0]
        dir_name = os.path.dirname(image_path)
        fixed_dir = os.path.join(dir_name, 'outline_fixed')
        os.makedirs(fixed_dir, exist_ok=True)

        output_path = os.path.join(fixed_dir, f'{base_name}_gaps_fixed.png')
        result_img.save(output_path)

        return True, output_path

    def fill_small_holes(self, binary: np.ndarray, max_hole_size: int = 5) -> np.ndarray:
        from scipy import ndimage

        filled = binary.copy()
        inverted = ~binary

        labeled, num_features = ndimage.label(inverted)

        for i in range(1, num_features + 1):
            component = labeled == i
            if np.sum(component) <= max_hole_size:
                filled[component] = 1

        return filled


class JitterAutoCorrection:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.jitter_threshold = self.config.get('jitter_threshold', 2.0)

    def correct_animation_jitter(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        if len(frame_paths) < 2:
            return False, [], {'error': 'Need at least 2 frames'}

        centers = []
        for path in frame_paths:
            if os.path.exists(path):
                center = self.get_sprite_center(path)
                if center:
                    centers.append((path, center))

        if len(centers) < 2:
            return False, [], {'error': 'Could not find centers'}

        ref_x = sum(c[1][0] for c in centers) / len(centers)
        ref_y = sum(c[1][1] for c in centers) / len(centers)

        corrections = []
        output_dir = os.path.join(os.path.dirname(frame_paths[0]), 'jitter_corrected')
        os.makedirs(output_dir, exist_ok=True)

        for path, center in centers:
            offset_x = ref_x - center[0]
            offset_y = ref_y - center[1]

            dist = np.sqrt(offset_x**2 + offset_y**2)

            if dist > self.jitter_threshold:
                img = Image.open(path).convert('RGBA')
                corrected = self.apply_correction(img, int(offset_x), int(offset_y))

                base_name = os.path.splitext(os.path.basename(path))[0]
                output_path = os.path.join(output_dir, f'{base_name}_jitter_fixed.png')
                corrected.save(output_path)
                corrections.append(output_path)
            else:
                corrections.append(path)

        avg_jitter = sum(np.sqrt((ref_x - c[1][0])**2 + (ref_y - c[1][1])**2) for c in centers) / len(centers)

        return True, corrections, {
            'avg_jitter': avg_jitter,
            'corrected_count': sum(1 for c in corrections if 'jitter_fixed' in c)
        }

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

    def apply_correction(self, img: Image.Image, offset_x: int, offset_y: int) -> Image.Image:
        result = Image.new('RGBA', img.size, (0, 0, 0, 0))

        x = img.width // 2 + offset_x
        y = img.height // 2 + offset_y

        x = max(0, min(x, result.width - img.width))
        y = max(0, min(y, result.height - img.height))

        result.paste(img, (x, y), img)
        return result

    def detect_frame_drift(self, frame_paths: List[str]) -> Dict:
        if not frame_paths:
            return {'drifting': False, 'frames': []}

        centers = []
        for path in frame_paths:
            if os.path.exists(path):
                center = self.get_sprite_center(path)
                if center:
                    centers.append((path, center))

        if len(centers) < 2:
            return {'drifting': False, 'frames': []}

        first_center = centers[0][1]
        last_center = centers[-1][1]

        drift = np.sqrt((last_center[0] - first_center[0])**2 + (last_center[1] - first_center[1])**2)

        drifting = drift > self.jitter_threshold * 2

        drifting_frames = []
        for i, (path, center) in enumerate(centers):
            frame_drift = np.sqrt((center[0] - first_center[0])**2 + (center[1] - first_center[1])**2)
            if frame_drift > self.jitter_threshold:
                drifting_frames.append({'frame': i, 'path': path, 'drift': frame_drift})

        return {
            'drifting': drifting,
            'total_drift': drift,
            'drifting_frames': drifting_frames,
            'threshold': self.jitter_threshold
        }


class AutoFixPipeline:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)

        self.alignment_fixer = AlignmentAutoFix(self.config)
        self.palette_fixer = PaletteAutoFix(self.config)
        self.outline_fixer = OutlineAutoFix(self.config)
        self.jitter_fixer = JitterAutoCorrection(self.config)

    def auto_fix_animation(self, frame_paths: List[str]) -> Dict:
        results = {
            'alignment': {'fixed': [], 'skipped': []},
            'palette': {'fixed': [], 'skipped': 0},
            'outline': {'fixed': [], 'skipped': []},
            'jitter': {'fixed': [], 'skipped': 0},
            'summary': {}
        }

        jitter_result = self.jitter_fixer.detect_frame_drift(frame_paths)
        if jitter_result['drifting']:
            success, fixed_paths, jitter_data = self.jitter_fixer.correct_animation_jitter(frame_paths)
            results['jitter']['fixed'] = fixed_paths
            frame_paths = fixed_paths
        else:
            results['jitter']['skipped'] = len(frame_paths)

        success, palette_fixed, palette_data = self.palette_fixer.normalize_animation_palette(frame_paths)
        if success:
            results['palette']['fixed'] = palette_fixed
            frame_paths = palette_fixed
        else:
            results['palette']['skipped'] = len(frame_paths)

        aligned_results = self.alignment_fixer.fix_animation_alignment(frame_paths)
        for success, msg in aligned_results:
            if 'aligned' in msg:
                results['alignment']['skipped'].append(msg)
            else:
                results['alignment']['fixed'].append(msg)

        results['summary'] = {
            'total_frames': len(frame_paths),
            'jitter_corrected': len(results['jitter']['fixed']),
            'palette_normalized': len(results['palette']['fixed']),
            'alignment_corrected': len(results['alignment']['fixed']),
            'outline_corrected': len(results['outline']['fixed'])
        }

        return results

    def auto_fix_sprite(self, image_path: str) -> Dict:
        results = {
            'alignment': None,
            'palette': None,
            'outline': None,
            'fixed_path': None
        }

        success, msg = self.alignment_fixer.fix_sprite_alignment(image_path)
        results['alignment'] = {'success': success, 'path': msg}

        if success and msg != "Already aligned":
            image_path = msg

        success, msg = self.palette_fixer.fix_inconsistent_shading(image_path)
        results['palette'] = {'success': success, 'path': msg}

        if success and 'shading' in msg:
            image_path = msg

        success, msg = self.outline_fixer.fix_outline_thickness(image_path)
        results['outline'] = {'success': success, 'path': msg}

        results['fixed_path'] = image_path

        return results