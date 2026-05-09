import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from typing import Dict, List, Tuple, Optional


class VisualDebugger:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.debug_dir = self.config.get('debug_dir', 'debug')
        self.frame_width = self.config.get('frame_width', 64)
        self.frame_height = self.config.get('frame_height', 64)

    def generate_all_previews(self, frame_paths: List[str], output_dir: str = None) -> Dict:
        output_dir = output_dir or self.debug_dir
        os.makedirs(output_dir, exist_ok=True)

        results = {
            'alignment_previews': self.generate_alignment_previews(frame_paths, output_dir),
            'jitter_overlays': self.generate_jitter_overlays(frame_paths, output_dir),
            'palette_previews': self.generate_palette_previews(frame_paths, output_dir),
            'silhouette_previews': self.generate_silhouette_previews(frame_paths, output_dir),
            'outline_previews': self.generate_outline_previews(frame_paths, output_dir)
        }

        self.generate_combined_report(results, output_dir)

        return results

    def generate_alignment_previews(self, frame_paths: List[str], output_dir: str) -> List[str]:
        preview_paths = []
        os.makedirs(os.path.join(output_dir, 'alignment'), exist_ok=True)

        all_centers = []
        for path in frame_paths:
            if os.path.exists(path):
                center = self.get_sprite_center(path)
                if center:
                    all_centers.append((path, center))

        if not all_centers:
            return []

        ref_x = sum(c[0] for _, c in all_centers) / len(all_centers)
        ref_y = sum(c[1] for _, c in all_centers) / len(all_centers)

        for i, (path, center) in enumerate(all_centers):
            img = Image.open(path).convert('RGBA')
            draw = ImageDraw.Draw(img)

            offset_x = ref_x - center[0]
            offset_y = ref_y - center[1]

            draw.ellipse([center[0] - 3, center[1] - 3, center[0] + 3, center[1] + 3], fill='red', outline='white')
            draw.ellipse([ref_x - 3, ref_y - 3, ref_x + 3, ref_y + 3], fill='green', outline='white')

            if abs(offset_x) > 2 or abs(offset_y) > 2:
                draw.line([center[0], center[1], ref_x, ref_y], fill='yellow', width=2)

            output_path = os.path.join(output_dir, 'alignment', f'alignment_{i:03d}.png')
            img.save(output_path)
            preview_paths.append(output_path)

        return preview_paths

    def generate_jitter_overlays(self, frame_paths: List[str], output_dir: str) -> List[str]:
        overlay_paths = []
        os.makedirs(os.path.join(output_dir, 'jitter'), exist_ok=True)

        centers = []
        for path in frame_paths:
            if os.path.exists(path):
                center = self.get_sprite_center(path)
                if center:
                    centers.append((path, center))

        if len(centers) < 2:
            return []

        ref_x = sum(c[0] for _, c in centers) / len(centers)
        ref_y = sum(c[1] for _, c in centers) / len(centers)

        for i, (path, center) in enumerate(centers):
            img = Image.open(path).convert('RGBA')
            draw = ImageDraw.Draw(img)

            jitter_amount = np.sqrt((center[0] - ref_x)**2 + (center[1] - ref_y)**2)

            color = 'red' if jitter_amount > 2 else 'green'

            draw.ellipse([center[0] - 4, center[1] - 4, center[0] + 4, center[1] + 4], fill=color, outline='white')
            draw.line([center[0], center[1], ref_x, ref_y], fill='yellow', width=2)

            text = f"J:{jitter_amount:.1f}"
            draw.text((5, 5), text, fill='white')

            output_path = os.path.join(output_dir, 'jitter', f'jitter_{i:03d}.png')
            img.save(output_path)
            overlay_paths.append(output_path)

        return overlay_paths

    def generate_palette_previews(self, frame_paths: List[str], output_dir: str) -> List[str]:
        preview_paths = []
        os.makedirs(os.path.join(output_dir, 'palette'), exist_ok=True)

        from collections import Counter

        for i, path in enumerate(frame_paths):
            if not os.path.exists(path):
                continue

            img = Image.open(path).convert('RGBA')
            arr = np.array(img)

            alpha = arr[:, :, 3]
            mask = alpha > 127

            pixels = arr[mask]
            colors = [tuple(p[:3]) for p in pixels]
            color_counts = Counter(colors)

            palette_img = Image.new('RGB', (img.width, img.height + 40), (30, 30, 30))
            palette_img.paste(img, (0, 0))

            draw = ImageDraw.Draw(palette_img)

            x = 5
            y = img.height + 5
            for color, count in color_counts.most_common(16):
                r, g, b = color
                draw.rectangle([x, y, x + 15, y + 15], fill=(r, g, b), outline='white')
                x += 20
                if x > img.width - 20:
                    x = 5
                    y += 20

            output_path = os.path.join(output_dir, 'palette', f'palette_{i:03d}.png')
            palette_img.save(output_path)
            preview_paths.append(output_path)

        return preview_paths

    def generate_silhouette_previews(self, frame_paths: List[str], output_dir: str) -> List[str]:
        preview_paths = []
        os.makedirs(os.path.join(output_dir, 'silhouette'), exist_ok=True)

        for i, path in enumerate(frame_paths):
            if not os.path.exists(path):
                continue

            img = Image.open(path).convert('RGBA')
            arr = np.array(img)

            alpha = arr[:, :, 3]
            silhouette = (alpha > 127).astype(np.uint8) * 255

            silhouette_img = Image.fromarray(silhouette, mode='L')
            silhouette_rgb = Image.merge('RGB', [silhouette_img, silhouette_img, silhouette_img])

            preview_path = os.path.join(output_dir, 'silhouette', f'silhouette_{i:03d}.png')
            silhouette_rgb.save(preview_path)
            preview_paths.append(preview_path)

        return preview_paths

    def generate_outline_previews(self, frame_paths: List[str], output_dir: str) -> List[str]:
        preview_paths = []
        os.makedirs(os.path.join(output_dir, 'outline'), exist_ok=True)

        for i, path in enumerate(frame_paths):
            if not os.path.exists(path):
                continue

            img = Image.open(path).convert('RGBA')
            arr = np.array(img)

            gray = np.array(img.convert('L'))
            binary = gray > 127

            edges = self.detect_edges(binary)

            preview = img.copy()
            draw = ImageDraw.Draw(preview)

            outline_color = None
            outline_count = 0

            for y in range(arr.shape[0]):
                for x in range(arr.shape[1]):
                    if edges[y, x]:
                        if outline_color is None:
                            outline_color = tuple(arr[y, x, :3])
                        outline_count += 1

            if outline_color:
                r, g, b = outline_color
                for y in range(arr.shape[0]):
                    for x in range(arr.shape[1]):
                        if edges[y, x]:
                            draw.point((x, y), fill=(255, 0, 0))

            avg_thickness = outline_count / (2 * (img.width + img.height)) if img.width + img.height > 0 else 0

            draw.text((5, 5), f"T:{avg_thickness:.1f}", fill='white')

            output_path = os.path.join(output_dir, 'outline', f'outline_{i:03d}.png')
            preview.save(output_path)
            preview_paths.append(output_path)

        return preview_paths

    def detect_edges(self, binary_img: np.ndarray) -> np.ndarray:
        padded = np.pad(binary_img, 1, mode='constant', constant_values=False)
        up = padded[:-2, 1:-1]
        down = padded[2:, 1:-1]
        left = padded[1:-1, :-2]
        right = padded[1:-1, 2:]
        edges = (binary_img != up) | (binary_img != down) | (binary_img != left) | (binary_img != right)
        return edges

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

    def generate_combined_report(self, results: Dict, output_dir: str) -> str:
        report_path = os.path.join(output_dir, 'debug_report.txt')

        with open(report_path, 'w') as f:
            f.write("VISUAL DEBUG REPORT\n")
            f.write("=" * 50 + "\n\n")

            f.write("ALIGNMENT PREVIEWS\n")
            f.write(f"  Count: {len(results.get('alignment_previews', []))}\n\n")

            f.write("JITTER OVERLAYS\n")
            f.write(f"  Count: {len(results.get('jitter_overlays', []))}\n\n")

            f.write("PALETTE PREVIEWS\n")
            f.write(f"  Count: {len(results.get('palette_previews', []))}\n\n")

            f.write("SILHOUETTE PREVIEWS\n")
            f.write(f"  Count: {len(results.get('silhouette_previews', []))}\n\n")

            f.write("OUTLINE PREVIEWS\n")
            f.write(f"  Count: {len(results.get('outline_previews', []))}\n\n")

        return report_path

    def create_frame_comparison_grid(self, frame_paths: List[str], output_path: str, cols: int = 4) -> bool:
        if not frame_paths:
            return False

        valid_frames = [f for f in frame_paths if os.path.exists(f)]
        if not valid_frames:
            return False

        rows = (len(valid_frames) + cols - 1) // cols

        frame_width = self.frame_width
        frame_height = self.frame_height

        grid_width = cols * frame_width
        grid_height = rows * frame_height

        grid = Image.new('RGB', (grid_width, grid_height), (50, 50, 50))

        for i, path in enumerate(valid_frames):
            img = Image.open(path).convert('RGB')
            if img.width != frame_width or img.height != frame_height:
                img = img.resize((frame_width, frame_height), Image.NEAREST)

            row = i // cols
            col = i % cols

            x = col * frame_width
            y = row * frame_height

            grid.paste(img, (x, y))

        grid.save(output_path)
        return True

    def create_animated_gif_preview(self, frame_paths: List[str], output_path: str, fps: int = 8) -> bool:
        valid_frames = [f for f in frame_paths if os.path.exists(f)]
        if not valid_frames:
            return False

        frames = []
        for path in valid_frames:
            img = Image.open(path).convert('RGBA')
            if img.width != self.frame_width or img.height != self.frame_height:
                img = img.resize((self.frame_width, self.frame_height), Image.NEAREST)
            frames.append(img)

        if not frames:
            return False

        duration = 1000 // fps

        frames[0].save(
            output_path,
            save_all=True,
            append_images=frames[1:],
            duration=duration,
            loop=0
        )

        return True