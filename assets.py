from __future__ import annotations

import os
import random
from functools import lru_cache
from typing import List

import pygame

import settings

Surface = pygame.Surface


def _project_path(filename: str) -> str:
    """Возвращает полный путь к файлу в папке проекта."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, filename)


@lru_cache(maxsize=1)
def load_background() -> Surface:
    """Загружает тайл фона и масштабирует его под размер одного экрана."""
    path = _project_path("giant_background.png")
    
    try:
        image = pygame.image.load(path).convert_alpha()
        # Масштабируем картинку так, чтобы она заполняла один виртуальный экран
        return pygame.transform.smoothscale(image, (settings.VIRTUAL_WIDTH, settings.VIRTUAL_HEIGHT))
    except (FileNotFoundError, pygame.error):
        # Если фона нет, создаем простой темный квадрат
        surf = pygame.Surface((settings.VIRTUAL_WIDTH, settings.VIRTUAL_HEIGHT))
        surf.fill(settings.COLOR_BG)
        # Рисуем пару звезд для красоты
        for _ in range(20):
            x = random.randint(0, settings.VIRTUAL_WIDTH)
            y = random.randint(0, settings.VIRTUAL_HEIGHT)
            pygame.draw.circle(surf, (50, 50, 70), (x, y), 1)
        return surf


@lru_cache(maxsize=1)
def load_main_planets() -> List[Surface]:
    """Загружает большие декоративные планеты."""
    planets: List[Surface] = []
    # Имена файлов, которые ожидаем найти
    filenames = ["planet_1.png", "planet_2.png", "planet_3.png"]
    
    for name in filenames:
        path = _project_path(name)
        if os.path.exists(path):
            try:
                surf = pygame.image.load(path).convert_alpha()
                target_size = 80
                planets.append(pygame.transform.smoothscale(surf, (target_size, target_size)))
            except pygame.error:
                continue
    return planets


def _small_planets_root() -> str:
    """
    Ищет папку с пакетом маленьких планет.
    Проверяет текущую директорию и вложенную папку 'data' или 'assets'.
    """
    base = os.path.dirname(os.path.abspath(__file__))
    target_folder_name = "SBS - 2D Planet Pack - Small 128x128"
    
    # 1. Проверяем прямо здесь
    candidate = os.path.join(base, target_folder_name, "Small 128x128")
    if os.path.isdir(candidate):
        return candidate

    # 2. Рекурсивный поиск (если папка лежит где-то рядом)
    for root, dirs, _ in os.walk(base):
        if target_folder_name in dirs:
            return os.path.join(root, target_folder_name, "Small 128x128")
            
    return ""


@lru_cache(maxsize=1)
def load_food_textures() -> List[Surface]:
    """
    Загружает все доступные картинки для еды.
    Если картинок нет — генерирует программные круги.
    """
    root = _small_planets_root()
    textures: List[Surface] = []
    
    # Размер еды на экране (квадрат, в который вписан круг)
    target_size = settings.FOOD_RADIUS * 4  # чуть больше радиуса для красоты

    # Пытаемся загрузить из папки
    if root and os.path.isdir(root):
        for dirpath, _, filenames in os.walk(root):
            for filename in filenames:
                if not filename.lower().endswith(".png"):
                    continue
                full_path = os.path.join(dirpath, filename)
                try:
                    surf = pygame.image.load(full_path).convert_alpha()
                    surf = pygame.transform.smoothscale(surf, (target_size, target_size))
                    textures.append(surf)
                except Exception:
                    continue

    # Если ничего не нашли или папки нет — пробуем загрузить moon_to_eat.png
    if not textures:
        fallback_path = _project_path("moon_to_eat.png")
        if os.path.exists(fallback_path):
            try:
                moon = pygame.image.load(fallback_path).convert_alpha()
                moon = pygame.transform.smoothscale(moon, (target_size, target_size))
                textures.append(moon)
            except Exception:
                pass

    # Если всё ещё пусто — создаем программные заглушки (цветные кружочки)
    if not textures:
        colors = [settings.COLOR_FOOD, (100, 255, 100), (100, 100, 255), (255, 100, 255)]
        for color in colors:
            dummy = pygame.Surface((target_size, target_size), pygame.SRCALPHA)
            pygame.draw.circle(
                dummy,
                color,
                (target_size // 2, target_size // 2),
                target_size // 3  # Рисуем чуть меньше поверхности
            )
            textures.append(dummy)

    return textures


def random_food_surface() -> Surface:
    """Возвращает случайную текстуру для еды."""
    textures = load_food_textures()
    return random.choice(textures)