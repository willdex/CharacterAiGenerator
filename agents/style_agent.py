import os
from typing import Dict, List, Tuple, Optional
from PIL import Image
import numpy as np
from validators import JitterValidator, PaletteValidator, OutlineValidator, SilhouetteValidator


class StyleAgent:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.jitter_validator = JitterValidator(self.config.get('jitter', {}))
        self.palette_validator = PaletteValidator(self.config.get('palette', {}))
        self.outline_validator = OutlineValidator(self.config.get('outline', {}))
        self.silhouette_validator = SilhouetteValidator(self.config.get('silhouette', {}))
        self.style_rules = self.load_style_rules()

    def load_style_rules(self) -> Dict:
        default_rules = {
            'outline_color': (26, 26, 26),
            'outline_thickness_range': (1, 3),
            'max_colors': 16,
            'min_solid_pixels': 500,
            'accepted_styles': ['dark_medieval', 'fantasy', 'rpg', 'platformer'],
            'pixel_density': 64
        }
        return default_rules

    def validate_sprite(self, sprite_path: str, metadata: Dict = None) -> Tuple[bool, Dict]:
        results = {
            'sprite_path': sprite_path,
            'valid': True,
            'checks': {},
            'errors': [],
            'warnings': []
        }

        valid, errors = self.outline_validator.validate(sprite_path, metadata)
        results['checks']['outline'] = {'valid': valid, 'errors': errors}
        if not valid:
            results['valid'] = False
            results['errors'].extend(errors)

        valid, errors = self.silhouette_validator.validate(sprite_path, metadata)
        results['checks']['silhouette'] = {'valid': valid, 'errors': errors}
        if not valid:
            results['valid'] = False
            results['errors'].extend(errors)

        valid, errors, data = self.palette_validator.validate_animation_palette([sprite_path])
        results['checks']['palette'] = {'valid': valid, 'data': data, 'errors': errors}
        if not valid:
            results['valid'] = False
            results['errors'].extend(errors)

        return results['valid'], results

    def validate_animation(self, frame_paths: List[str]) -> Tuple[bool, Dict]:
        results = {
            'frame_count': len(frame_paths),
            'valid': True,
            'checks': {},
            'errors': [],
            'warnings': []
        }

        valid, errors, jitter_data = self.jitter_validator.validate_frames(frame_paths)
        results['checks']['jitter'] = {'valid': valid, 'data': jitter_data, 'errors': errors}
        if not valid:
            results['valid'] = False
            results['errors'].extend(errors)

        valid, errors, silhouette_data = self.silhouette_validator.validate_animation_silhouettes(frame_paths)
        results['checks']['silhouette'] = {'valid': valid, 'data': silhouette_data, 'errors': errors}
        if not valid:
            results['valid'] = False
            results['errors'].extend(errors)

        valid, errors, palette_data = self.palette_validator.validate_animation_palette(frame_paths)
        results['checks']['palette'] = {'valid': valid, 'data': palette_data, 'errors': errors}
        if not valid:
            results['warnings'].extend(errors)

        valid, errors, outline_data = self.validate_outline_consistency(frame_paths)
        results['checks']['outline'] = {'valid': valid, 'data': outline_data, 'errors': errors}
        if not valid:
            results['warnings'].extend(errors)

        return results['valid'], results

    def validate_outline_consistency(self, frame_paths: List[str]) -> Tuple[bool, List[str], Dict]:
        errors = []
        thicknesses = []
        colors = []

        for path in frame_paths:
            if os.path.exists(path):
                img = Image.open(path)
                thickness = self.outline_validator.measure_outline_thickness(img)
                thicknesses.append(thickness)
                colors.append(self.outline_validator.check_outline_color(img))

        if not thicknesses:
            return False, ['No valid frames'], {}

        avg_thickness = sum(thicknesses) / len(thicknesses)
        thickness_variance = sum((t - avg_thickness) ** 2 for t in thicknesses) / len(thicknesses)
        consistent_colors = sum(1 for c in colors if c) / len(colors) if colors else 0

        if thickness_variance > 1.0:
            errors.append(f"Outline thickness variance too high: {thickness_variance:.2f}")

        if consistent_colors < 0.8:
            errors.append(f"Outline color inconsistency: {consistent_colors:.0%} frames match")

        result = {
            'avg_thickness': avg_thickness,
            'thickness_variance': thickness_variance,
            'color_consistency': consistent_colors
        }

        return len(errors) == 0, errors, result

    def check_style_consistency(self, sprites: List[Dict]) -> Tuple[bool, List[str]]:
        errors = []

        if len(sprites) < 2:
            return True, []

        reference_palette = None
        reference_outline = None

        for sprite in sprites:
            if 'palette' in sprite:
                palette = sprite['palette']
                if reference_palette is None:
                    reference_palette = palette
                elif palette != reference_palette:
                    errors.append(f"Palette mismatch: {sprite.get('id', 'unknown')} differs from reference")

            if 'outline' in sprite:
                outline = sprite['outline']
                if reference_outline is None:
                    reference_outline = outline
                elif outline != reference_outline:
                    errors.append(f"Outline mismatch: {sprite.get('id', 'unknown')} differs from reference")

        return len(errors) == 0, errors

    def get_style_report(self, validation_results: Dict) -> Dict:
        report = {
            'summary': 'Style validation report',
            'total_checks': len(validation_results.get('checks', {})),
            'passed': sum(1 for c in validation_results.get('checks', {}).values() if c.get('valid', False)),
            'failed': sum(1 for c in validation_results.get('checks', {}).values() if not c.get('valid', False)),
            'recommendations': []
        }

        checks = validation_results.get('checks', {})

        if 'jitter' in checks and not checks['jitter']['valid']:
            report['recommendations'].append("Adjust frame alignment to reduce jitter")
            if 'data' in checks['jitter']:
                jitter_data = checks['jitter']['data']
                if 'overall_jitter' in jitter_data:
                    report['recommendations'].append(f"Current jitter: {jitter_data['overall_jitter']:.2f}px")

        if 'outline' in checks and not checks['outline']['valid']:
            report['recommendations'].append("Normalize outline thickness across frames")

        if 'palette' in checks and not checks['palette']['valid']:
            report['recommendations'].append("Consolidate color palette for consistency")

        if 'silhouette' in checks and not checks['silhouette']['valid']:
            report['recommendations'].append("Adjust frames to maintain consistent body proportions")

        return report