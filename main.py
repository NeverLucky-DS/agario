import sys
import pygame

import settings
from states import GameState, MenuState


def main():
    # Инициализация окна и виртуальной поверхности
    window_surface, virtual_surface = settings.init_pygame()
    clock = pygame.time.Clock()

    # --- ФОНОВАЯ МУЗЫКА ---
    # Если файла нет, игра не упадет, просто будет тишина
    try:
        pygame.mixer.music.load("Drifting Memories.mp3")
        pygame.mixer.music.set_volume(0.5)
        pygame.mixer.music.play(-1)  # -1 = бесконечный повтор
    except Exception:
        print("Music file not found or mixer error. Playing without music.")

    # Начинаем с меню
    current_state: GameState = MenuState()

    running = True
    while running:
        # dt - время в секундах, прошедшее с прошлого кадра (для плавного движения)
        dt = clock.tick(settings.FPS) / 1000.0
        keys = pygame.key.get_pressed()

        # --- ОБРАБОТКА СОБЫТИЙ ---
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                break
            
            # ВАЖНО: Пересчет координат мыши
            # Окно большое (960x540), а логика игры маленькая (320x180).
            # Нам нужно "сжать" координаты мыши, чтобы они совпадали с кнопками.
            if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                # Копируем словарь атрибутов события, чтобы изменить pos
                event_kwargs = event.dict.copy()
                x, y = event.pos
                
                # Формула масштабирования
                scale_x = settings.VIRTUAL_WIDTH / settings.WINDOW_WIDTH
                scale_y = settings.VIRTUAL_HEIGHT / settings.WINDOW_HEIGHT
                
                new_x = int(x * scale_x)
                new_y = int(y * scale_y)
                
                event_kwargs["pos"] = (new_x, new_y)
                
                # Создаем новое событие с правильными координатами
                event = pygame.event.Event(event.type, event_kwargs)

            # Передаем событие в текущее состояние (Меню или Игра)
            new_state = current_state.handle_event(event)
            if new_state is not None:
                current_state = new_state

        if not running:
            break

        # --- ОБНОВЛЕНИЕ ЛОГИКИ ---
        new_state = current_state.update(dt, keys)
        if new_state is not None:
            current_state = new_state

        # --- ОТРИСОВКА ---
        # 1. Рисуем всё на маленький "виртуальный" экран
        current_state.draw(virtual_surface)

        # 2. Растягиваем маленький экран на всё окно
        # transform.scale делает "резкое" пиксельное масштабирование
        scaled_surface = pygame.transform.scale(
            virtual_surface, 
            (settings.WINDOW_WIDTH, settings.WINDOW_HEIGHT)
        )
        
        # 3. Выводим на экран пользователя
        window_surface.blit(scaled_surface, (0, 0))

        # (Раньше здесь рисовалась рамка assets.load_bottom_border, мы её убрали)

        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()