import os
import json
from typing import Dict, List, Optional


class CharacterConfigManager:
    def __init__(self, config_dir: str = None):
        self.config_dir = config_dir or os.path.join(os.path.dirname(__file__), 'characters')
        os.makedirs(self.config_dir, exist_ok=True)

    def load_config(self, character_id: str) -> Optional[Dict]:
        config_path = os.path.join(self.config_dir, f'{character_id}.json')

        if not os.path.exists(config_path):
            config_path = os.path.join(self.config_dir, f'{character_id}.JSON')
            if not os.path.exists(config_path):
                return None

        with open(config_path, 'r') as f:
            return json.load(f)

    def save_config(self, character_id: str, config: Dict) -> bool:
        config_path = os.path.join(self.config_dir, f'{character_id}.json')

        try:
            with open(config_path, 'w') as f:
                json.dump(config, f, indent=4)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False

    def list_characters(self) -> List[str]:
        if not os.path.exists(self.config_dir):
            return []

        characters = []
        for f in os.listdir(self.config_dir):
            if f.endswith('.json'):
                characters.append(f.replace('.json', ''))

        return sorted(characters)

    def validate_config(self, config: Dict) -> tuple[bool, List[str]]:
        errors = []

        required_fields = ['character', 'style']
        for field in required_fields:
            if field not in config:
                errors.append(f"Missing required field: {field}")

        if 'animations' in config:
            animations = config['animations']
            if not isinstance(animations, dict):
                errors.append("'animations' must be a dictionary")
            else:
                for anim_name, anim_config in animations.items():
                    if 'frames' not in anim_config:
                        errors.append(f"Animation '{anim_name}' missing 'frames' field")
                    if 'fps' not in anim_config:
                        errors.append(f"Animation '{anim_name}' missing 'fps' field")

        return len(errors) == 0, errors

    def create_from_template(self, character_id: str, style: str, animations: List[str]) -> Dict:
        template = {
            "character": character_id,
            "style": style,
            "description": f"{style} character",
            "palette": {
                "primary": [139, 90, 43, 255],
                "secondary": [101, 67, 33, 255],
                "skin": [185, 140, 100, 255],
                "outline": [26, 26, 26, 255]
            },
            "animations": {},
            "parts": {},
            "frame_width": 64,
            "frame_height": 64
        }

        for anim in animations:
            for direction in ['front', 'left', 'right', 'back']:
                key = f"{anim}_{direction}"
                template["animations"][key] = {
                    "frames": 4,
                    "fps": 8,
                    "loop": True
                }

        return template


STYLE_PALETTES = {
    "dark_medieval": {
        "primary": [139, 90, 43, 255],
        "secondary": [101, 67, 33, 255],
        "skin": [185, 140, 100, 255],
        "outline": [26, 26, 26, 255]
    },
    "fantasy": {
        "primary": [70, 130, 180, 255],
        "secondary": [106, 90, 205, 255],
        "skin": [255, 218, 185, 255],
        "outline": [25, 25, 112, 255]
    },
    "pixel_art": {
        "primary": [200, 200, 200, 255],
        "secondary": [150, 150, 150, 255],
        "skin": [255, 220, 177, 255],
        "outline": [0, 0, 0, 255]
    },
    "rpg": {
        "primary": [34, 139, 34, 255],
        "secondary": [0, 100, 0, 255],
        "skin": [255, 228, 196, 255],
        "outline": [0, 0, 0, 255]
    }
}


def get_style_palette(style: str) -> Dict:
    return STYLE_PALETTES.get(style, STYLE_PALETTES["dark_medieval"])