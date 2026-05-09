from abc import ABC, abstractmethod
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np


class BaseValidator(ABC):
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.errors = []
        self.warnings = []

    @abstractmethod
    def validate(self, image_path: str, metadata: Dict = None) -> Tuple[bool, List[str]]:
        pass

    def get_errors(self) -> List[str]:
        return self.errors

    def get_warnings(self) -> List[str]:
        return self.warnings

    def clear(self):
        self.errors = []
        self.warnings = []

    def load_image(self, image_path: str) -> Optional[Image.Image]:
        try:
            return Image.open(image_path).convert('RGBA')
        except Exception as e:
            self.errors.append(f"Failed to load image: {e}")
            return None

    def get_image_array(self, image: Image.Image) -> np.ndarray:
        return np.array(image)

    def get_transparency_mask(self, image: Image.Image) -> np.ndarray:
        arr = self.get_image_array(image)
        if arr.shape[2] == 4:
            return arr[:, :, 3] > 0
        return np.ones((arr.shape[0], arr.shape[1]), dtype=bool)

    def get_color_histogram(self, image: Image.Image, mask: np.ndarray = None) -> Dict[tuple, int]:
        arr = self.get_image_array(image)
        if mask is None:
            mask = self.get_transparency_mask(image)

        colors = {}
        height, width = arr.shape[:2]

        for y in range(height):
            for x in range(width):
                if mask[y, x]:
                    color = tuple(arr[y, x, :3])
                    colors[color] = colors.get(color, 0) + 1

        return colors

    def extract_palette(self, image: Image.Image, max_colors: int = 16) -> List[tuple]:
        arr = self.get_image_array(image)
        colors = {}

        for y in range(arr.shape[0]):
            for x in range(arr.shape[1]):
                if arr[y, x, 3] > 0:
                    color = tuple(arr[y, x, :3])
                    colors[color] = colors.get(color, 0) + 1

        sorted_colors = sorted(colors.items(), key=lambda x: x[1], reverse=True)
        return [color for color, count in sorted_colors[:max_colors]]

    def check_outline_continuity(self, image: Image.Image) -> bool:
        arr = self.get_image_array(image)
        alpha = arr[:, :, 3]

        for y in range(1, alpha.shape[0] - 1):
            for x in range(1, alpha.shape[1] - 1):
                if alpha[y, x] == 0:
                    neighbors = [
                        alpha[y-1, x], alpha[y+1, x],
                        alpha[y, x-1], alpha[y, x+1]
                    ]
                    if sum(1 for n in neighbors if n > 0) >= 3:
                        return False

        return True

    def measure_jitter(self, frames: List[Image.Image]) -> float:
        if len(frames) < 2:
            return 0.0

        center_x_values = []
        center_y_values = []

        for frame in frames:
            arr = self.get_image_array(frame)
            alpha = arr[:, :, 3] > 0

            rows = np.any(alpha, axis=1)
            cols = np.any(alpha, axis=0)

            if np.any(rows) and np.any(cols):
                center_y = np.where(rows)[0].mean()
                center_x = np.where(cols)[0].mean()
                center_x_values.append(center_x)
                center_y_values.append(center_y)

        if len(center_x_values) < 2:
            return 0.0

        x_variance = np.var(center_x_values) if len(center_x_values) > 1 else 0
        y_variance = np.var(center_y_values) if len(center_y_values) > 1 else 0

        return float(x_variance + y_variance)

    def get_silhouette(self, image: Image.Image) -> np.ndarray:
        arr = self.get_image_array(image)
        alpha = arr[:, :, 3] > 0

        silhouette = np.zeros_like(alpha, dtype=int)
        silhouette[alpha] = 1

        return silhouette

    def normalize_silhouette(self, image: Image.Image, target_width: int = 64, target_height: int = 64) -> np.ndarray:
        arr = self.get_image_array(image)
        alpha = arr[:, :, 3] > 0

        rows = np.any(alpha, axis=1)
        cols = np.any(alpha, axis=0)

        if not np.any(rows) or not np.any(cols):
            return np.zeros((target_height, target_width), dtype=int)

        y_min, y_max = np.where(rows)[0].min(), np.where(rows)[0].max()
        x_min, x_max = np.where(cols)[0].min(), np.where(cols)[0].max()

        silhouette = alpha[y_min:y_max+1, x_min:x_max+1]

        from PIL import Image as PILImage
        resized = PILImage.fromarray((silhouette * 255).astype(np.uint8), mode='L')
        resized = resized.resize((target_width, target_height), PILImage.NEAREST)

        return np.array(resized) > 127