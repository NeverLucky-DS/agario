from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Tuple, Optional

import pygame

import settings
from entities import Player, Food, Bot, Cell, spawn_food, spawn_bots
import assets

Vec2 = pygame.math.Vector2


class GameState:
    """Абстрактное состояние игры (Меню, Игра и т.д.)."""

    def handle_event(self, event: pygame.event.Event) -> Optional["GameState"]:
        return None

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> Optional["GameState"]:
        return None

    def draw(self, surface: pygame.Surface):
        raise NotImplementedError


@dataclass
class MenuItem:
    text: str
    action: str


class MenuState(GameState):
    """Главное меню."""

    def __init__(self):
        self.items: List[MenuItem] = [
            MenuItem("START GAME", "start"),
            MenuItem("QUIT", "quit"),
        ]
        self.selected_index = 0
        self._item_rects: List[pygame.Rect] = []

    def handle_event(self, event: pygame.event.Event) -> Optional[GameState]:
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected_index = (self.selected_index - 1) % len(self.items)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected_index = (self.selected_index + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._activate_item(self.selected_index)
        
        elif event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(self._item_rects):
                if rect.collidepoint(event.pos):
                    self.selected_index = i
                    break
        
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._item_rects):
                if rect.collidepoint(event.pos):
                    return self._activate_item(i)
        return None

    def _activate_item(self, index: int) -> Optional[GameState]:
        chosen = self.items[index]
        if chosen.action == "start":
            return PlayState()
        elif chosen.action == "quit":
            pygame.event.post(pygame.event.Event(pygame.QUIT))
        return None

    def draw(self, surface: pygame.Surface):
        # Рисуем фон + затемнение
        bg = assets.load_background()
        surface.blit(bg, (0, 0))
        
        overlay = pygame.Surface((settings.VIRTUAL_WIDTH, settings.VIRTUAL_HEIGHT))
        overlay.fill((0, 0, 0))
        overlay.set_alpha(160)
        surface.blit(overlay, (0, 0))

        # Заголовок
        title_font = settings.get_font(20)
        menu_font = settings.get_font(12)

        title_surf = title_font.render("MINI AGAR.IO", False, settings.COLOR_TEXT)
        title_rect = title_surf.get_rect(center=(settings.VIRTUAL_WIDTH // 2, 50))
        surface.blit(title_surf, title_rect)

        # Кнопки
        self._item_rects = []
        base_y = 100
        spacing = 30
        button_w = 120
        button_h = 22

        for i, item in enumerate(self.items):
            is_selected = (i == self.selected_index)
            rect = pygame.Rect(0, 0, button_w, button_h)
            rect.center = (settings.VIRTUAL_WIDTH // 2, base_y + i * spacing)
            self._item_rects.append(rect)

            bg_color = (40, 40, 70) if is_selected else (20, 20, 30)
            border_color = settings.COLOR_TEXT if is_selected else settings.COLOR_TEXT_DIM
            
            pygame.draw.rect(surface, bg_color, rect)
            pygame.draw.rect(surface, border_color, rect, 2 if is_selected else 1)

            text_surf = menu_font.render(item.text, False, settings.COLOR_TEXT)
            text_rect = text_surf.get_rect(center=rect.center)
            surface.blit(text_surf, text_rect)


class PlayState(GameState):
    """Основной игровой процесс."""

    def __init__(self):
        # Центрируем игрока в мире
        start_pos = Vec2(settings.WORLD_WIDTH / 2, settings.WORLD_HEIGHT / 2)
        self.player = Player(start_pos)
        
        self.food: List[Food] = spawn_food(settings.FOOD_COUNT)
        self.bots: List[Bot] = spawn_bots(settings.BOT_COUNT)
        
        # Осколки игрока после деления
        self.split_cells: List[Cell] = []
        
        # Камера начинает с позиции игрока
        self.camera = Vec2(
            start_pos.x - settings.VIRTUAL_WIDTH / 2, 
            start_pos.y - settings.VIRTUAL_HEIGHT / 2
        )
        
        self.game_over = False
        self.time_since_game_over = 0.0
        
        # Декорации
        self.decor_planets = self._create_decor_planets()

    def handle_event(self, event: pygame.event.Event) -> Optional[GameState]:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return MenuState()
            if event.key == pygame.K_SPACE and not self.game_over:
                self._try_split_player()
        return None

    def update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> Optional[GameState]:
        if self.game_over:
            self.time_since_game_over += dt
            if self.time_since_game_over > 3.0:
                return MenuState()
            return None

        # 1. ОБНОВЛЕНИЕ ИГРОКА И ОСКОЛКОВ
        self.player.update(dt, (settings.WORLD_WIDTH, settings.WORLD_HEIGHT), keys)
        for cell in self.split_cells:
            # Осколки двигаются туда же, куда смотрит игрок (но со своей инерцией)
            cell.move_with_direction(dt, (settings.WORLD_WIDTH, settings.WORLD_HEIGHT), self.player.last_direction)

        # 2. МЕХАНИКА СЛИЯНИЯ (RE-MERGE)
        # Проверяем, могут ли осколки слиться обратно в игрока или друг в друга
        if self.split_cells:
            remaining_cells = []
            for cell in self.split_cells:
                merged = False
                # Пробуем слить с основным игроком
                if self.player.can_merge and cell.can_merge:
                    dist = self.player.pos.distance_to(cell.pos)
                    # Если центры близко (меньше радиуса большего объекта)
                    if dist < self.player.radius:
                        self.player.grow_from_cell(cell)
                        merged = True
                
                if not merged:
                    remaining_cells.append(cell)
            self.split_cells = remaining_cells

        # 3. ОБНОВЛЕНИЕ БОТОВ
        # Прямоугольник камеры для оптимизации ботов
        camera_rect = pygame.Rect(self.camera.x, self.camera.y, settings.VIRTUAL_WIDTH, settings.VIRTUAL_HEIGHT)
        for bot in self.bots:
            bot.update(dt, self.player, self.food, camera_rect)

        # 4. СТОЛКНОВЕНИЯ С ЕДОЙ
        self._handle_food_collisions()

        # 5. СТОЛКНОВЕНИЯ С БОТАМИ (PvE)
        self._handle_bot_collisions()
        
        # 6. БОТЫ ЕДЯТ ДРУГ ДРУГА (PvP)
        self._handle_bot_vs_bot()

        # 7. СПАВН НОВОЙ ЕДЫ
        if len(self.food) < settings.FOOD_COUNT:
            needed = settings.FOOD_COUNT - len(self.food)
            self.food.extend(spawn_food(needed))

        # 8. ПЛАВНАЯ КАМЕРА
        self._update_camera()

        return None

    def _update_camera(self):
        """Плавное следование камеры за игроком."""
        half_w = settings.VIRTUAL_WIDTH / 2
        half_h = settings.VIRTUAL_HEIGHT / 2

        # Целевая точка - центр игрока (или средняя точка между всеми осколками)
        # Для простоты следим за главной клеткой
        target_x = self.player.pos.x - half_w
        target_y = self.player.pos.y - half_h

        # Ограничиваем цель границами мира, чтобы не видеть пустоту слишком много
        target_x = max(-50, min(settings.WORLD_WIDTH - settings.VIRTUAL_WIDTH + 50, target_x))
        target_y = max(-50, min(settings.WORLD_HEIGHT - settings.VIRTUAL_HEIGHT + 50, target_y))

        # Lerp (Линейная интерполяция) для плавности
        # 0.05 - коэффициент "вязкости". Меньше = плавнее.
        self.camera.x += (target_x - self.camera.x) * 0.05
        self.camera.y += (target_y - self.camera.y) * 0.05

    def _handle_food_collisions(self):
        remaining_food = []
        # Собираем всех "едоков" игрока в один список
        player_cells = [self.player] + self.split_cells

        for f in self.food:
            eaten = False
            
            # Проверка игрока
            for p_cell in player_cells:
                if p_cell.collides_with(f):
                    p_cell.grow_from_food(f)
                    eaten = True
                    break
            
            if eaten: continue

            # Проверка ботов
            for bot in self.bots:
                if bot.collides_with(f):
                    bot.grow_from_food(f)
                    eaten = True
                    break
            
            if not eaten:
                remaining_food.append(f)
        
        self.food = remaining_food

    def _handle_bot_collisions(self):
        """Логика поедания игрока ботами и наоборот."""
        remaining_bots = []
        player_cells = [self.player] + self.split_cells

        for bot in self.bots:
            bot_alive = True
            
            # Проверка для каждой клетки игрока
            # Копируем список, так как можем удалять split_cells
            for p_cell in list(player_cells):
                if not bot_alive: break
                
                if p_cell.collides_with(bot):
                    # Игрок ест бота
                    if p_cell.can_eat(bot):
                        p_cell.grow_from_cell(bot)
                        bot_alive = False
                    # Бот ест игрока
                    elif bot.can_eat(p_cell):
                        # Если съели главного игрока - Game Over
                        if p_cell is self.player:
                            self.game_over = True
                            self.time_since_game_over = 0.0
                        else:
                            # Съели осколок
                            if p_cell in self.split_cells:
                                self.split_cells.remove(p_cell)
                                player_cells.remove(p_cell)
                                bot.grow_from_cell(p_cell)

            if bot_alive:
                remaining_bots.append(bot)
        
        self.bots = remaining_bots

    def _handle_bot_vs_bot(self):
        # Простая квадратичная проверка
        for i in range(len(self.bots)):
            if self.bots[i] is None: continue
            for j in range(i + 1, len(self.bots)):
                if self.bots[j] is None: continue
                
                a = self.bots[i]
                b = self.bots[j]
                
                if a.collides_with(b):
                    if a.can_eat(b):
                        a.grow_from_cell(b)
                        self.bots[j] = None
                    elif b.can_eat(a):
                        b.grow_from_cell(a)
                        self.bots[i] = None
                        break # 'a' съеден, дальше его не проверяем
        
        self.bots = [b for b in self.bots if b is not None]

    def _try_split_player(self):
        """Деление игрока пробелом."""
        # Минимальная масса для деления (радиус ~20)
        min_mass_radius = settings.PLAYER_START_RADIUS * 1.5
        if self.player.mass < min_mass_radius ** 2:
            return
            
        # Лимит осколков
        if len(self.split_cells) >= 8:
            return

        new_mass = self.player.mass / 2.0
        self.player.mass = new_mass
        self.player.radius = math.sqrt(new_mass)
        
        # Кулдаун слияния (30 секунд)
        self.player.can_merge = False
        self.player.merge_timer = 15.0

        # Направление выстрела
        direction = self.player.last_direction
        if direction.length_squared() == 0:
            direction = Vec2(1, 0)
        direction = direction.normalize()

        # Спавним новый шар чуть впереди
        spawn_pos = self.player.pos + direction * (self.player.radius * 2)
        
        new_cell = Cell(spawn_pos, math.sqrt(new_mass), settings.COLOR_PLAYER, settings.PLAYER_BASE_SPEED)
        
        # ДАЕМ ПИНОК (Импульс)
        new_cell.momentum = direction * 800.0  # Сила выстрела
        new_cell.can_merge = False
        new_cell.merge_timer = 15.0

        self.split_cells.append(new_cell)

    def _create_decor_planets(self) -> List[Tuple[pygame.Surface, Vec2]]:
        planets = assets.load_main_planets()
        if not planets: return []
        
        result = []
        # Фиксированные красивые позиции
        positions = [
            Vec2(settings.WORLD_WIDTH * 0.2, settings.WORLD_HEIGHT * 0.2),
            Vec2(settings.WORLD_WIDTH * 0.8, settings.WORLD_HEIGHT * 0.3),
            Vec2(settings.WORLD_WIDTH * 0.5, settings.WORLD_HEIGHT * 0.8),
        ]
        
        for i, pos in enumerate(positions):
            # Берем планету по кругу
            surf = planets[i % len(planets)]
            result.append((surf, pos))
        return result

    def draw(self, surface: pygame.Surface):
        self._draw_grid(surface)

        # Декорации (под всем)
        for surf, world_pos in self.decor_planets:
            draw_pos = world_pos - self.camera
            if -100 < draw_pos.x < settings.VIRTUAL_WIDTH + 100 and -100 < draw_pos.y < settings.VIRTUAL_HEIGHT + 100:
                rect = surf.get_rect(center=(int(draw_pos.x), int(draw_pos.y)))
                surface.blit(surf, rect)

        # Еда
        for f in self.food:
            f.draw(surface, self.camera)
        
        # Боты
        for bot in self.bots:
            bot.draw(surface, self.camera)
            
        # Осколки игрока
        for cell in self.split_cells:
            cell.draw(surface, self.camera)
            
        # Сам игрок
        self.player.draw(surface, self.camera)

        # Интерфейс (HUD)
        self._draw_hud(surface)

    def _draw_grid(self, surface: pygame.Surface):
        """Рисует фон, сетку и ГРАНИЦЫ МИРА."""
        bg = assets.load_background()
        tile_w, tile_h = bg.get_width(), bg.get_height()

        surface.fill((0, 0, 0))

        # 1. Тайлы фона
        start_col = int(self.camera.x // tile_w)
        end_col = int((self.camera.x + settings.VIRTUAL_WIDTH) // tile_w) + 1
        start_row = int(self.camera.y // tile_h)
        end_row = int((self.camera.y + settings.VIRTUAL_HEIGHT) // tile_h) + 1

        for row in range(start_row, end_row):
            for col in range(start_col, end_col):
                # Рисуем только если тайл в пределах мира (0..2)
                if 0 <= row < settings.WORLD_TILES_Y and 0 <= col < settings.WORLD_TILES_X:
                    draw_x = col * tile_w - self.camera.x
                    draw_y = row * tile_h - self.camera.y
                    surface.blit(bg, (int(draw_x), int(draw_y)))

        # 2. Сетка
        step = 40
        offset_x = -int(self.camera.x) % step
        offset_y = -int(self.camera.y) % step
        
        for x in range(offset_x, settings.VIRTUAL_WIDTH, step):
            pygame.draw.line(surface, settings.COLOR_GRID, (x, 0), (x, settings.VIRTUAL_HEIGHT))
        for y in range(offset_y, settings.VIRTUAL_HEIGHT, step):
            pygame.draw.line(surface, settings.COLOR_GRID, (0, y), (settings.VIRTUAL_WIDTH, y))

        # 3. КРАСНЫЕ ГРАНИЦЫ МИРА (ARENA BORDERS)
        # Рисуем рамку вокруг всего игрового мира
        border_rect = pygame.Rect(
            int(-self.camera.x), 
            int(-self.camera.y), 
            settings.WORLD_WIDTH, 
            settings.WORLD_HEIGHT
        )
        pygame.draw.rect(surface, settings.COLOR_BORDER, border_rect, 3)

    def _draw_hud(self, surface: pygame.Surface):
        font = settings.get_font(8)
        
        # Очки (масса)
        score = int(self.player.mass) + sum(int(c.mass) for c in self.split_cells)
        score_surf = font.render(f"MASS: {score}", False, settings.COLOR_TEXT)
        surface.blit(score_surf, (5, 5))

        # Подсказка
        hint_surf = font.render("SPACE - SPLIT | ESC - MENU", False, settings.COLOR_TEXT_DIM)
        surface.blit(hint_surf, (5, 15))

        # Game Over экран
        if self.game_over:
            big_font = settings.get_font(20)
            text = big_font.render("GAME OVER", False, settings.COLOR_BOT)
            rect = text.get_rect(center=(settings.VIRTUAL_WIDTH // 2, settings.VIRTUAL_HEIGHT // 2))
            surface.blit(text, rect)