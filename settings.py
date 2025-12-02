import pygame

# --- НАСТРОЙКИ ОКНА ---
WINDOW_WIDTH = 960
WINDOW_HEIGHT = 540
WINDOW_TITLE = "Mini Agar.io (Pixel Art Edition)"
FPS = 60

# --- ВИРТУАЛЬНОЕ РАЗРЕШЕНИЕ ---
# Мы рендерим игру в маленьком разрешении, а потом растягиваем.
# Это дает тот самый "пиксельный" стиль.
VIRTUAL_WIDTH = 320
VIRTUAL_HEIGHT = 180

# --- РАЗМЕРЫ МИРА ---
# Мир состоит из 3x3 экранов (бэкграундов)
WORLD_TILES_X = 3
WORLD_TILES_Y = 3
WORLD_WIDTH = VIRTUAL_WIDTH * WORLD_TILES_X
WORLD_HEIGHT = VIRTUAL_HEIGHT * WORLD_TILES_Y

# --- ЦВЕТА (R, G, B) ---
COLOR_BG = (18, 18, 28)       # Темно-синий космос
COLOR_GRID = (30, 30, 50)     # Тусклая сетка
COLOR_BORDER = (200, 50, 50)  # Красная граница мира

COLOR_PLAYER = (80, 200, 120) # Зеленоватый
COLOR_BOT = (200, 80, 120)    # Красноватый
COLOR_FOOD = (240, 220, 120)  # Желтая еда

COLOR_TEXT = (230, 230, 255)
COLOR_TEXT_DIM = (140, 140, 180)

# --- ИГРОВЫЕ ПАРАМЕТРЫ ---
PLAYER_START_RADIUS = 14
# Базовая скорость чуть выше, так как будет затухание от массы
PLAYER_BASE_SPEED = 150.0

# Параметры ботов
BOT_MIN_RADIUS = 10
BOT_MAX_RADIUS = 40
BOT_COUNT = 8
BOT_BASE_SPEED = 120.0

# Еда
FOOD_RADIUS = 4
FOOD_COUNT = 200

def init_pygame():
    """Инициализация Pygame и создание поверхностей."""
    pygame.init()
    
    # Звук
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()
    except Exception:
        pass

    pygame.display.set_caption(WINDOW_TITLE)
    pygame.font.init()

    # Основное окно (реальное разрешение)
    window_surface = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    
    # Виртуальная поверхность (пиксельное разрешение)
    virtual_surface = pygame.Surface((VIRTUAL_WIDTH, VIRTUAL_HEIGHT))

    return window_surface, virtual_surface


def get_font(size: int) -> pygame.font.Font:
    """Возвращает пиксельный или системный шрифт."""
    preferred_fonts = ["Pixel NES", "Press Start 2P", "Courier New", "Consolas"]
    for name in preferred_fonts:
        try:
            return pygame.font.SysFont(name, size)
        except Exception:
            continue
    return pygame.font.SysFont(None, size)