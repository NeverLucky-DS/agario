from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Tuple, List, Optional

import pygame

import settings
import assets

Vec2 = pygame.math.Vector2
Color = Tuple[int, int, int]


@dataclass
class GameObject:
    """Базовый игровой объект в мире."""
    pos: Vec2
    radius: float
    color: Color

    def draw(self, surface: pygame.Surface, camera: Vec2):
        """Рисует объект с учетом смещения камеры."""
        # Вычисляем позицию на экране
        draw_pos = self.pos - camera
        
        # Простая оптимизация: не рисуем, если объект далеко за пределами экрана
        # (добавляем запас radius * 2)
        screen_x, screen_y = int(draw_pos.x), int(draw_pos.y)
        if (screen_x + self.radius < 0 or screen_x - self.radius > settings.VIRTUAL_WIDTH or
            screen_y + self.radius < 0 or screen_y - self.radius > settings.VIRTUAL_HEIGHT):
            return

        pygame.draw.circle(surface, self.color, (screen_x, screen_y), int(self.radius))

    def collides_with(self, other: "GameObject") -> bool:
        """Проверка столкновения кругов."""
        dist_sq = self.pos.distance_squared_to(other.pos)
        r_sum = self.radius + other.radius
        return dist_sq < r_sum * r_sum


class Food(GameObject):
    """Еда (статичные спрайты)."""

    def __init__(self, pos: Vec2, image: pygame.Surface):
        # Радиус берем из картинки, чтобы коллизия была честной
        radius = image.get_width() / 2
        super().__init__(pos, radius, settings.COLOR_FOOD)
        self.image = image

    def draw(self, surface: pygame.Surface, camera: Vec2):
        draw_pos = self.pos - camera
        
        # Проверка видимости
        if (draw_pos.x + self.radius < 0 or draw_pos.x - self.radius > settings.VIRTUAL_WIDTH or
            draw_pos.y + self.radius < 0 or draw_pos.y - self.radius > settings.VIRTUAL_HEIGHT):
            return

        rect = self.image.get_rect(center=(int(draw_pos.x), int(draw_pos.y)))
        surface.blit(self.image, rect)


class Cell(GameObject):
    """
    Живая клетка (Игрок или Бот).
    Обладает массой, скоростью и инерцией.
    """

    def __init__(self, pos: Vec2, radius: float, color: Color, base_speed: float):
        super().__init__(pos, radius, color)
        self.mass = radius * radius
        self.base_speed = base_speed
        
        # --- ФИЗИКА ---
        # Вектор импульса (для отталкивания при делении)
        self.momentum = Vec2(0, 0)
        
        # --- ЛОГИКА СЛИЯНИЯ ---
        # Таймер в секундах, пока клетка не может слиться обратно
        self.merge_timer = 0.0
        self.can_merge = True

    @property
    def speed(self) -> float:
        """Скорость зависит от массы. Чем больше, тем медленнее."""
        if self.mass <= 0: return self.base_speed
        # Формула, похожая на оригинальный Agar.io
        return self.base_speed / math.pow(self.mass, 0.44) * 10.0

    def move_with_direction(self, dt: float, world_size: Tuple[int, int], direction: Vec2):
        """
        Обновляет позицию клетки.
        direction: вектор желаемого направления (от ввода или AI).
        """
        
        # 1. Управляемое движение (Input)
        if direction.length_squared() > 0:
            # Нормализуем, чтобы по диагонали не было быстрее
            dir_norm = direction.normalize()
            self.pos += dir_norm * self.speed * dt

        # 2. Инерционное движение (Momentum)
        # Если есть импульс (после деления), применяем его
        if self.momentum.length_squared() > 1.0:
            self.pos += self.momentum * dt
            # Сильное трение: импульс быстро гаснет
            self.momentum *= 0.92

        # 3. Ограничение границами мира
        w, h = world_size
        self.pos.x = max(self.radius, min(w - self.radius, self.pos.x))
        self.pos.y = max(self.radius, min(h - self.radius, self.pos.y))

        # 4. Обновление таймера слияния
        if not self.can_merge:
            self.merge_timer -= dt
            if self.merge_timer <= 0:
                self.can_merge = True

    def grow_from_food(self, food: Food):
        """Поедание еды увеличивает массу."""
        # S = pi * r^2, массу считаем пропорционально площади
        # Добавляем площадь еды к нашей площади
        added_mass = food.radius * food.radius
        self.mass += added_mass
        self.radius = math.sqrt(self.mass)

    def grow_from_cell(self, other: "Cell"):
        """Поедание другой клетки."""
        self.mass += other.mass
        self.radius = math.sqrt(self.mass)

    def can_eat(self, other: "Cell") -> bool:
        """Правило: чтобы съесть, нужно быть на 10% больше."""
        return self.radius > other.radius * 1.10


class Player(Cell):
    """Игрок. Управляется клавиатурой."""

    def __init__(self, pos: Vec2):
        super().__init__(pos, settings.PLAYER_START_RADIUS, settings.COLOR_PLAYER, settings.PLAYER_BASE_SPEED)
        # Запоминаем последнее направление для стрельбы при делении
        self.last_direction = Vec2(1, 0)

    def update(self, dt: float, world_size: Tuple[int, int], keys: pygame.key.ScancodeWrapper):
        direction = Vec2(0, 0)
        
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            direction.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            direction.y += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            direction.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            direction.x += 1
            
        if direction.length_squared() > 0:
            self.last_direction = direction.normalize()
            
        self.move_with_direction(dt, world_size, direction)


class Bot(Cell):
    """Бот. Управляется простым AI."""

    def __init__(self, pos: Vec2, radius: float):
        super().__init__(pos, radius, settings.COLOR_BOT, settings.BOT_BASE_SPEED)
        self._target = self._random_target()
        self._retarget_time = 0.0

    def _random_target(self) -> Vec2:
        return Vec2(
            random.uniform(self.radius, settings.WORLD_WIDTH - self.radius),
            random.uniform(self.radius, settings.WORLD_HEIGHT - self.radius),
        )

    def update(self, dt: float, player: Player, food: List[Food], camera_rect: pygame.Rect):
        """
        Логика бота:
        1. Если видит игрока и может съесть -> Атака.
        2. Если видит игрока и игрок больше -> Бегство.
        3. Иначе -> Ищет ближайшую еду.
        """
        
        # Проверяем, виден ли игрок на экране бота (упрощенно считаем "экраном" область вокруг бота)
        # Но для простоты используем camera_rect, если бот попадает в экран игрока, он реагирует
        # Для более умных ботов можно проверять distance_to(player) < 300
        
        dist_to_player = self.pos.distance_to(player.pos)
        is_player_near = dist_to_player < 400  # Видит игрока за 400 пикселей

        direction = Vec2(0, 0)

        if is_player_near:
            if self.can_eat(player):
                # Атака
                direction = player.pos - self.pos
            elif player.can_eat(self):
                # Бегство (от вектора игрока)
                direction = self.pos - player.pos
            else:
                # Нейтрально (поиск еды)
                direction = self._find_nearest_food(food)
        else:
            # Спокойное состояние
            direction = self._find_nearest_food(food)

        # Если еды нет или вектор нулевой - блуждаем
        if direction.length_squared() == 0:
            self._retarget_time -= dt
            if self._retarget_time <= 0 or self.pos.distance_to(self._target) < 10:
                self._target = self._random_target()
                self._retarget_time = random.uniform(2.0, 5.0)
            direction = self._target - self.pos

        self.move_with_direction(dt, (settings.WORLD_WIDTH, settings.WORLD_HEIGHT), direction)

    def _find_nearest_food(self, food_list: List[Food]) -> Vec2:
        """Ищет ближайшую еду. Возвращает вектор к ней или (0,0)."""
        nearest_food = None
        nearest_dist_sq = float("inf")
        
        # Оптимизация: проверяем не всю еду, а случайную выборку, если еды слишком много
        check_list = food_list if len(food_list) < 50 else random.sample(food_list, 50)

        for f in check_list:
            d2 = self.pos.distance_squared_to(f.pos)
            if d2 < nearest_dist_sq:
                nearest_dist_sq = d2
                nearest_food = f
        
        if nearest_food:
            return nearest_food.pos - self.pos
        return Vec2(0, 0)


def spawn_food(count: int) -> List[Food]:
    items: List[Food] = []
    attempts = 0
    while len(items) < count and attempts < count * 2:
        image = assets.random_food_surface()
        radius = image.get_width() / 2
        pos = Vec2(
            random.uniform(radius, settings.WORLD_WIDTH - radius),
            random.uniform(radius, settings.WORLD_HEIGHT - radius),
        )
        items.append(Food(pos, image))
        attempts += 1
    return items


def spawn_bots(count: int) -> List[Bot]:
    bots: List[Bot] = []
    for _ in range(count):
        radius = random.uniform(settings.BOT_MIN_RADIUS, settings.BOT_MAX_RADIUS)
        pos = Vec2(
            random.uniform(radius, settings.WORLD_WIDTH - radius),
            random.uniform(radius, settings.WORLD_HEIGHT - radius),
        )
        bots.append(Bot(pos, radius))
    return bots