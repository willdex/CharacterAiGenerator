# Character AI Generator - Pipeline v1.0

Sistema modular de generación de personajes 2D para Unity con soporte para rigging, animación frame-based, validación, y exportación directa.

## Arquitectura del Sistema

```
ai-sprite-pipeline/
├── agents/                    # Sistema de agentes IA para validación
│   ├── alignment_agent.py     # Valida consistencia de pose entre frames
│   ├── animation_agent.py     # Controla lógica de frames y timing
│   ├── consistency_agent.py   # Detecta drift visual entre frames
│   ├── palette_agent.py       # Analiza y normaliza paletas de color
│   └── style_agent.py         # Mantiene consistencia de estilo
│
├── assembly/                  # Módulo de ensamblaje de personajes
│   └── character_assembler.py # Compositing de partes modulares
│       ├── PartLayer          # Clase para capas con pivot y offset
│       ├── CharacterAssembler # Ensambla personajes desde PNGs reales
│       ├── PaletteSwapSystem  # Sistema de intercambio de paletas
│       └── CharacterVariationBuilder # Genera variaciones de personajes
│
├── assets/                    # Assets y generación procedural
│   ├── asset_indexer.py       # Indexa y categoriza assets
│   └── part_generator.py      # Generador de partes procedural
│       ├── generate_placeholder_frame() # PLACEHOLDER -Deshabilitar-
│       └── draw_rectangle()   # PLACEHOLDER -Deshabilitar-
│
├── configs/                   # Configuraciones de personajes
│   ├── characters/            # Definiciones de personajes
│   │   ├── blacksmith.json
│   │   ├── npc_farmer.json
│   │   ├── npc_guard.json
│   │   ├── npc_merchant.json
│   │   ├── npc_villager_male.json
│   │   ├── npc_villager_female.json
│   │   └── npc_blacksmith.json
│   └── master/                # Templates y configs globales
│       ├── character_template.json
│       └── master_warrior.json
│
├── debug/                     # Herramientas de debug
│   └── visual_debugger.py     # Visualización de debugging
│
├── export/                    # Exportación a Unity
│   ├── unity_exporter.py      # Exportador base Unity
│   └── unity_rig_export.py   # Exportador con soporte rigging
│       ├── SpriteSlicer       # Divide spritesheets en partes
│       ├── PartSeparator      # Separa partes de personaje
│       └── UnityRigExporter   # Genera scripts C# y prefabs
│
├── hashing/                   # Sistema de hashing
│   └── sprite_hasher.py       # Detección de duplicados
│
├── metadata/                  # Gestión de metadatos
│   ├── metadata_manager.py    # Admin metadata de sprites
│   └── sprite_schema.json     # Schema de validación
│
├── production/                # Pipeline de producción completo
│   ├── one_button_build.py    # Build completo en un comando
│   │   └── generate_placeholder_frame() # PLACEHOLDER -Deshabilitar-
│   └── unity_auto_pipeline.py # Pipeline automatizado Unity
│
├── rigging/                   # Sistema de rigging para Unity 2D
│   └── rigging_system.py
│       ├── PartMetadata       # Metadatos de partes (pivot, bounds)
│       ├── PivotEditor        # Editor de pivots
│       ├── PartValidator      # Validador de partes
│       └── RiggingSystem      # Sistema de rigging completo
│
├── skills/                    # Skills especializados
│   ├── build_spritesheet.py   # Construye spritesheets
│   ├── character_builder.py   # Constructor de personajes
│   ├── palette_swap.py        # Swaps de paleta
│   └── validate_animation.py  # Valida animaciones
│
├── validators/               # Sistema de validación
│   ├── base_validator.py      # Clase base para validators
│   ├── jitter_validator.py    # Detecta jitter entre frames
│   ├── outline_validator.py   # Valida contornos
│   ├── palette_validator.py   # Valida paletas de color
│   └── silhouette_validator.py # Valida siluetas
│
├── auto_fix/                 # Sistema de auto-corrección
│   └── auto_fix.py           # Corrige issues automáticamente
│
└── main.py                   # CLI principal
```

## Características Implementadas

### 1. Sistema de Ensamblaje (assembly/)
- **PartLayer**: Compositing de capas con pivots y offsets
- **CharacterAssembler**: Ensambla personajes desde PNGs reales
- **PaletteSwapSystem**: Cambio de paletas para variaciones
- **Debug logging** obligatorio de assets cargados
- Validación de assets PIL.Image (no placeholders)

### 2. Sistema de Rigging (rigging/)
- **PartMetadata**: Metadata con pivot, bounds, categoría
- **PivotEditor**: Editor visual de pivots
- **PartValidator**: Valida resolución y aspecto
- **Skeleton data**: Genera datos de esqueleto para Unity
- **Unity rig scripts**: Genera C# para Unity 2D Animation

### 3. Exportación Unity (export/)
- **SpriteSlicer**: Divide spritesheets en partes individuales
- **PartSeparator**: Separa automáticamente partes de personaje
- **UnityRigExporter**: Genera scripts C#, prefabs JSON, physics
- **UnityAutoPipeline**: Pipeline automatizado de exportación

### 4. Validación (validators/)
- **JitterValidator**: Detecta movimiento inconsistente
- **OutlineValidator**: Valida contornos y edges
- **PaletteValidator**: Valida consistencia de color
- **SilhouetteValidator**: Valida siluetas entre frames
- **BaseValidator**: Clase base para validators

### 5. Sistema de Agentes (agents/)
- **AlignmentAgent**: Valida alineación de poses
- **AnimationAgent**: Controla timing y frame rate
- **ConsistencyAgent**: Detecta drift visual
- **PaletteAgent**: Analiza y normaliza paletas
- **StyleAgent**: Mantiene consistencia de estilo

### 6. Pipeline de Producción (production/)
- **OneButtonBuild**: Build completo en un comando
- **UnityAutoPipeline**: Pipeline automatizado
- Soporte para batch builds

### 7. Características Auxiliares
- **Palette swap**: Cambio de paletas para variaciones
- **Spritesheet builder**: Construcción de spritesheets
- **Character builder**: Constructor de personajes
- **Sprite hasher**: Detección de duplicados

## Estados de Assets

### Personajes Completos
- `blacksmith`: Torso + Head (pivots corregidos)
- `npc_villager_male`: Completo con animaciones idle + walk
- `npc_villager_female`: Completo
- `npc_merchant`: Placeholder
- `npc_farmer`: Placeholder
- `npc_guard`: Placeholder

### Partes Disponibles
```
assets/master_character/blacksmith/
├── head/head.png           # 512x512, pivot=[256, 330]
├── torso/torso.png         # 512x512, pivot=[256, 256]
└── reference/             # Solo referencia, NOrenderizar
```

## Próximos Pasos - Implementación Pendiente

### Alta Prioridad

#### 1. Sistema de Animación Modular (animation/)
```
animation/
├── animator.py            # Controlador principal de animaciones
├── pose_loader.py         # Carga poses desde PNGs
├── tween_engine.py        # Interpolación entre poses
├── direction_resolver.py  # Resuelve 8 direcciones
└── blend_controller.py   # Blend entre animaciones
```
**Estado**: NO IMPLEMENTADO
**Necesario para**: Animaciones walk, idle, attack

#### 2. Completar Partes de Blacksmith
```
assets/master_character/blacksmith/
├── arms/arms.png          # FALTA - Brazos completos
├── legs/legs.png          # FALTA - Piernas completas
├── boots/boots.png        # FALTA
├── belt/belt.png          # FALTA
└── head/head.png          # COMPLETO
```
**Estado**: FALTAN arms, legs, boots, belt
**Dependencias**: animation/pose_loader.py

#### 3. Unity Integration Suite
```
unity_integration/
├── SpriteSetup.cs         # Script para setup de sprites en Unity
├── BoneBinding.cs         # Binding de huesos a sprites
├── AnimationTimeline.cs   # Timeline para animaciones
└── RuntimePreview.cs      # Preview en runtime
```
**Estado**: Scripts básicos generados, falta validación

#### 4. Pipeline de Frame Generation
```
generation/
├── pose_generator.py     # Genera poses desde referencia
├── frame_interpolator.py  # Interpolación de frames
├── direction_generator.py # Genera 8 direcciones
└── timing_controller.py   # Control de timing
```
**Estado**: NO IMPLEMENTADO

#### 5. Placeholder Removal (CRÍTICO)
**Archivos con placeholders a deshabilitar**:
- `assets/part_generator.py` - `generate_placeholder_frame()`
- `production/one_button_build.py` - `generate_placeholder_frame()`
- `production/one_button_build.py:206-213` - `draw.rectangle()`

**Acción requerida**:
```python
# En assets/part_generator.py, producción/one_button_build.py:
# COMENTAR O ELIMINAR:
# - generate_placeholder_frames()
# - generate_placeholder_frame()
# - draw.rectangle() calls
```

### Media Prioridad

#### 6. Sistema de Variationes Avanzado
- Variation por equipment (armor, weapons)
- Variation por body type (male, female, child)
- Variation por clothing (cloth, leather, plate)

#### 7. Validator Suite Expansion
- Outline consistency entre frames
- Color palette normalized
- Silhouette validation
- Animation loop validation

#### 8. Batch Processing
- Soporte para múltiples personajes
- Parallel processing para generación
- Queue system para jobs grandes

### Baja Prioridad

#### 9. Editor UI (Tkinter/PyQt)
- Visual pivot editor
- Drag & drop part assembly
- Animation timeline viewer

#### 10. Web Interface
- API REST para generación
- Dashboard de progreso
- Asset library browser

## Comandos CLI

```bash
# Ensamblaje
python main.py assemble blacksmith              # Ensambla personaje
python main.py variants blacksmith               # Genera variaciones
python main.py sheet blacksmith                  # Crea spritesheet

# Rigging
python main.py create-structure blacksmith       # Crea estructura
python main.py auto-pivots blacksmith            # Auto-ajusta pivots
python main.py generate-rig blacksmith          # Genera rig Unity

# Exportación
python main.py export-unity blacksmith           # Exporta a Unity
python main.py slice spritesheet.png --width 512 --height 512 --output dir
python main.py separate image.png --output dir

# Legacy (frame-based)
python main.py build blacksmith                  # Build legacy
python main.py batch configs/                    # Batch build
```

## Dependencias

```
Pillow>=10.0.0
numpy>=1.24.0
```

## Hardware Target
- GT 730 + i3 + 16GB RAM
- Sin GPU pesada (NO SDXL, NO Flux)

## Notas de Desarrollo

- Los placeholders procedurales están **HABILITADOS** actualmente
- El sistema de animación frame-based está **PARCIALMENTE** implementado
- El sistema de rigging Unity está **FUNCIONAL** con scripts C# generados
- El ensamblaje de personajes usa **SOLO PNGs reales** (validación pendiente)

## Changelog v1.0

- Sistema de ensamblaje modular con pivot system
- Rigging system para Unity 2D Animation
- Exportador Unity con scripts C# y prefabs
- Sistema de validación con agentes IA
- Pipeline de producción completo
- Palette swap system
- Debug visual tools