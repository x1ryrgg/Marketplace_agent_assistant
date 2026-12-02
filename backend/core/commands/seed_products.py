
import asyncio
from decimal import Decimal

from sqlalchemy import select

from backend.core.database import async_session_maker, engine
from backend.core.models import Product, Category, Feature


PRODUCTS_DATA = [
    # HEADPHONES
    {
        "name": "JBL Tune 770NC",
        "brand": "JBL",
        "price": Decimal("8990.00"),
        "category": "headphones",
        "description": "Беспроводные полноразмерные наушники",
        "features": [
            "Адаптивное шумоподавление",
            "Bluetooth 5.3",
            "До 70 часов автономной работы",
            "Складная конструкция",
        ],
    },
    {
        "name": "Sony WH-1000XM5",
        "brand": "Sony",
        "price": Decimal("34990.00"),
        "category": "headphones",
        "description": "Премиальные беспроводные наушники с активным шумоподавлением",
        "features": [
            "Активное шумоподавление",
            "Bluetooth 5.2",
            "До 30 часов автономной работы",
            "Поддержка LDAC",
        ],
    },
    {
        "name": "Apple AirPods Pro 2",
        "brand": "Apple",
        "price": Decimal("27990.00"),
        "category": "headphones",
        "description": "Беспроводные внутриканальные наушники Apple",
        "features": [
            "Активное шумоподавление",
            "Пространственное аудио",
            "Защита от воды IPX4",
            "До 6 часов работы без подзарядки",
        ],
    },
    {
        "name": "Xiaomi Redmi Buds 5 Pro",
        "brand": "Xiaomi",
        "price": Decimal("6490.00"),
        "category": "headphones",
        "description": "Беспроводные внутриканальные наушники с гибридным шумоподавлением",
        "features": [
            "Гибридное шумоподавление",
            "Bluetooth 5.3",
            "До 38 часов автономной работы",
            "Поддержка LDAC",
        ],
    },
    {
        "name": "Bose QuietComfort Ultra",
        "brand": "Bose",
        "price": Decimal("49990.00"),
        "category": "headphones",
        "description": "Полноразмерные наушники с пространственным звуком",
        "features": [
            "Пространственный звук",
            "Активное шумоподавление",
            "Bluetooth 5.3",
            "До 24 часов автономной работы",
        ],
    },

    # TELEPHONE
    {
        "name": "Samsung Galaxy S24",
        "brand": "Samsung",
        "price": Decimal("69990.00"),
        "category": "telephone",
        "description": "Компактный флагманский смартфон Samsung",
        "features": [
            "AMOLED-дисплей 6.2 дюйма",
            "Процессор Exynos 2400",
            "Основная камера 50 Мп",
            "Защита от воды IP68",
        ],
    },
    {
        "name": "Apple iPhone 15 Pro",
        "brand": "Apple",
        "price": Decimal("129990.00"),
        "category": "telephone",
        "description": "Флагманский смартфон Apple с титановым корпусом",
        "features": [
            "Процессор Apple A17 Pro",
            "OLED-дисплей Super Retina XDR",
            "Основная камера 48 Мп",
            "Корпус из титана",
        ],
    },
    {
        "name": "Xiaomi 14T Pro",
        "brand": "Xiaomi",
        "price": Decimal("54990.00"),
        "category": "telephone",
        "description": "Производительный смартфон с быстрой зарядкой",
        "features": [
            "AMOLED-дисплей 144 Гц",
            "Процессор MediaTek Dimensity 9300+",
            "Основная камера 50 Мп",
            "Быстрая зарядка 120 Вт",
        ],
    },
    {
        "name": "Google Pixel 9",
        "brand": "Google",
        "price": Decimal("79990.00"),
        "category": "telephone",
        "description": "Смартфон Google с продвинутыми возможностями искусственного интеллекта",
        "features": [
            "Процессор Google Tensor G4",
            "OLED-дисплей 120 Гц",
            "Основная камера 50 Мп",
            "Интеграция с Google AI",
        ],
    },
    {
        "name": "OnePlus 12",
        "brand": "OnePlus",
        "price": Decimal("74990.00"),
        "category": "telephone",
        "description": "Флагманский смартфон OnePlus с высокой производительностью",
        "features": [
            "Процессор Snapdragon 8 Gen 3",
            "AMOLED-дисплей 120 Гц",
            "Основная камера 50 Мп",
            "Быстрая зарядка 100 Вт",
        ],
    },
    # KEYBOARD
    {
        "name": "Logitech MX Keys S",
        "brand": "Logitech",
        "price": Decimal("11990.00"),
        "category": "keyboard",
        "description": "Беспроводная офисная клавиатура с подсветкой",
        "features": [
            "Низкопрофильные клавиши",
            "Подключение Bluetooth",
            "Подсветка с автоматической регулировкой",
            "Подключение до трёх устройств",
        ],
    },
    {
        "name": "Keychron K2 Pro",
        "brand": "Keychron",
        "price": Decimal("9490.00"),
        "category": "keyboard",
        "description": "Компактная механическая клавиатура для работы и игр",
        "features": [
            "Механические переключатели",
            "Подключение Bluetooth 5.1",
            "Поддержка горячей замены переключателей",
            "Совместимость с Windows и macOS",
        ],
    },
    {
        "name": "HyperX Alloy Origins Core",
        "brand": "HyperX",
        "price": Decimal("8990.00"),
        "category": "keyboard",
        "description": "Компактная механическая игровая клавиатура",
        "features": [
            "Механические переключатели HyperX",
            "RGB-подсветка",
            "Алюминиевый корпус",
            "Съёмный USB-C кабель",
        ],
    },
    {
        "name": "Razer BlackWidow V4",
        "brand": "Razer",
        "price": Decimal("14990.00"),
        "category": "keyboard",
        "description": "Механическая игровая клавиатура с расширенными настройками",
        "features": [
            "Механические переключатели Razer",
            "RGB-подсветка Razer Chroma",
            "Программируемые клавиши",
            "Магнитная подставка для запястий",
        ],
    },
    {
        "name": "Redragon Kumara K552",
        "brand": "Redragon",
        "price": Decimal("3490.00"),
        "category": "keyboard",
        "description": "Бюджетная компактная механическая клавиатура",
        "features": [
            "Механические переключатели Outemu",
            "RGB-подсветка",
            "Компактная конструкция без цифрового блока",
            "Металлическая верхняя панель",
        ],
    },
    # GPU
    {
        "name": "NVIDIA GeForce RTX 4060",
        "brand": "NVIDIA",
        "price": Decimal("32990.00"),
        "category": "gpu",
        "description": "Видеокарта для современных игр и повседневных задач",
        "features": [
            "8 ГБ видеопамяти GDDR6",
            "Поддержка DLSS 3",
            "Архитектура Ada Lovelace",
            "Поддержка трассировки лучей",
        ],
    },
    {
        "name": "NVIDIA GeForce RTX 4070 SUPER",
        "brand": "NVIDIA",
        "price": Decimal("64990.00"),
        "category": "gpu",
        "description": "Производительная видеокарта для игр в высоком разрешении",
        "features": [
            "12 ГБ видеопамяти GDDR6X",
            "Поддержка DLSS 3",
            "Архитектура Ada Lovelace",
            "Поддержка трассировки лучей",
        ],
    },
    {
        "name": "AMD Radeon RX 7600",
        "brand": "AMD",
        "price": Decimal("27990.00"),
        "category": "gpu",
        "description": "Игровая видеокарта среднего бюджетного сегмента",
        "features": [
            "8 ГБ видеопамяти GDDR6",
            "Архитектура RDNA 3",
            "Поддержка FidelityFX",
            "Интерфейс PCI Express 4.0",
        ],
    },
    {
        "name": "AMD Radeon RX 7800 XT",
        "brand": "AMD",
        "price": Decimal("57990.00"),
        "category": "gpu",
        "description": "Видеокарта для игр в разрешении 1440p",
        "features": [
            "16 ГБ видеопамяти GDDR6",
            "Архитектура RDNA 3",
            "Поддержка FidelityFX Super Resolution",
            "Интерфейс PCI Express 4.0",
        ],
    },
    {
        "name": "NVIDIA GeForce RTX 4080 SUPER",
        "brand": "NVIDIA",
        "price": Decimal("109990.00"),
        "category": "gpu",
        "description": "Флагманская видеокарта для игр и графических задач",
        "features": [
            "16 ГБ видеопамяти GDDR6X",
            "Поддержка DLSS 3",
            "Архитектура Ada Lovelace",
            "Поддержка трассировки лучей",
        ],
    },

    # CPU
    {
        "name": "AMD Ryzen 5 5600",
        "brand": "AMD",
        "price": Decimal("11990.00"),
        "category": "cpu",
        "description": "Шестиядерный процессор для домашних и игровых ПК",
        "features": [
            "6 ядер и 12 потоков",
            "Сокет AM4",
            "Архитектура Zen 3",
            "Поддержка PCI Express 4.0",
        ],
    },
    {
        "name": "AMD Ryzen 7 5800X",
        "brand": "AMD",
        "price": Decimal("18990.00"),
        "category": "cpu",
        "description": "Восьмиядерный процессор для производительных систем",
        "features": [
            "8 ядер и 16 потоков",
            "Сокет AM4",
            "Архитектура Zen 3",
            "Максимальная частота до 4.7 ГГц",
        ],
    },
    {
        "name": "AMD Ryzen 5 7600",
        "brand": "AMD",
        "price": Decimal("19990.00"),
        "category": "cpu",
        "description": "Современный процессор для игровых компьютеров",
        "features": [
            "6 ядер и 12 потоков",
            "Сокет AM5",
            "Архитектура Zen 4",
            "Встроенная графика",
        ],
    },
    {
        "name": "Intel Core i5-14600KF",
        "brand": "Intel",
        "price": Decimal("27990.00"),
        "category": "cpu",
        "description": "Процессор Intel для игровых и рабочих систем",
        "features": [
            "14 ядер и 20 потоков",
            "Сокет LGA1700",
            "Гибридная архитектура",
            "Поддержка DDR4 и DDR5",
        ],
    },
    {
        "name": "AMD Ryzen 9 7950X",
        "brand": "AMD",
        "price": Decimal("54990.00"),
        "category": "cpu",
        "description": "Высокопроизводительный процессор для профессиональных задач",
        "features": [
            "16 ядер и 32 потока",
            "Сокет AM5",
            "Архитектура Zen 4",
            "Максимальная частота до 5.7 ГГц",
        ],
    },

    # TV
    {
        "name": "Xiaomi TV A2 43",
        "brand": "Xiaomi",
        "price": Decimal("24990.00"),
        "category": "tv",
        "description": "Компактный Smart TV для гостиной или спальни",
        "features": [
            "Диагональ 43 дюйма",
            "Разрешение 4K UHD",
            "Операционная система Android TV",
            "Поддержка Dolby Audio",
        ],
    },
    {
        "name": "Samsung UE50CU8000",
        "brand": "Samsung",
        "price": Decimal("42990.00"),
        "category": "tv",
        "description": "Универсальный телевизор с тонким корпусом",
        "features": [
            "Диагональ 50 дюймов",
            "Разрешение 4K UHD",
            "Технология Crystal UHD",
            "Smart TV",
        ],
    },
    {
        "name": "LG OLED C3 55",
        "brand": "LG",
        "price": Decimal("89990.00"),
        "category": "tv",
        "description": "OLED-телевизор с качественным изображением для кино и игр",
        "features": [
            "Диагональ 55 дюймов",
            "OLED-дисплей",
            "Разрешение 4K UHD",
            "Частота обновления 120 Гц",
        ],
    },
    {
        "name": "TCL 65C745",
        "brand": "TCL",
        "price": Decimal("69990.00"),
        "category": "tv",
        "description": "Большой телевизор с высокой частотой обновления",
        "features": [
            "Диагональ 65 дюймов",
            "Разрешение 4K UHD",
            "Частота обновления 144 Гц",
            "Поддержка HDR",
        ],
    },
    {
        "name": "Sony BRAVIA XR A80L 65",
        "brand": "Sony",
        "price": Decimal("149990.00"),
        "category": "tv",
        "description": "Премиальный OLED-телевизор для домашнего кинотеатра",
        "features": [
            "Диагональ 65 дюймов",
            "OLED-дисплей",
            "Процессор Cognitive Processor XR",
            "Поддержка Dolby Vision",
        ],
    },

    # MONITOR
    {
        "name": "AOC 24G2SP",
        "brand": "AOC",
        "price": Decimal("14990.00"),
        "category": "monitor",
        "description": "Игровой монитор для динамичных игр",
        "features": [
            "Диагональ 24 дюйма",
            "Разрешение Full HD",
            "Частота обновления 165 Гц",
            "Матрица IPS",
        ],
    },
    {
        "name": "Xiaomi Mi Monitor 27",
        "brand": "Xiaomi",
        "price": Decimal("17990.00"),
        "category": "monitor",
        "description": "Универсальный монитор для работы и развлечений",
        "features": [
            "Диагональ 27 дюймов",
            "Разрешение Full HD",
            "Матрица IPS",
            "Тонкие рамки",
        ],
    },
    {
        "name": "LG UltraGear 27GP850",
        "brand": "LG",
        "price": Decimal("34990.00"),
        "category": "monitor",
        "description": "Игровой монитор с высокой частотой обновления",
        "features": [
            "Диагональ 27 дюймов",
            "Разрешение QHD",
            "Частота обновления 165 Гц",
            "Матрица Nano IPS",
        ],
    },
    {
        "name": "Samsung Odyssey G5 32",
        "brand": "Samsung",
        "price": Decimal("29990.00"),
        "category": "monitor",
        "description": "Изогнутый игровой монитор с широким экраном",
        "features": [
            "Диагональ 32 дюйма",
            "Разрешение QHD",
            "Частота обновления 165 Гц",
            "Изогнутый экран",
        ],
    },
    {
        "name": "Dell UltraSharp U2723QE",
        "brand": "Dell",
        "price": Decimal("59990.00"),
        "category": "monitor",
        "description": "Профессиональный монитор для работы с графикой",
        "features": [
            "Диагональ 27 дюймов",
            "Разрешение 4K UHD",
            "Матрица IPS Black",
            "USB-C с поддержкой Power Delivery",
        ],
    },

    # MOUSE
    {
        "name": "Logitech G102 Lightsync",
        "brand": "Logitech",
        "price": Decimal("2490.00"),
        "category": "mouse",
        "description": "Бюджетная игровая мышь с RGB-подсветкой",
        "features": [
            "Оптический сенсор до 8000 DPI",
            "6 программируемых кнопок",
            "RGB-подсветка",
            "Проводное подключение USB",
        ],
    },
    {
        "name": "Razer DeathAdder V3",
        "brand": "Razer",
        "price": Decimal("7990.00"),
        "category": "mouse",
        "description": "Эргономичная игровая мышь для точного управления",
        "features": [
            "Оптический сенсор Focus Pro",
            "Разрешение до 30000 DPI",
            "6 программируемых кнопок",
            "Лёгкий корпус",
        ],
    },
    {
        "name": "Logitech G Pro X Superlight",
        "brand": "Logitech",
        "price": Decimal("10990.00"),
        "category": "mouse",
        "description": "Лёгкая беспроводная мышь для киберспорта",
        "features": [
            "Беспроводное подключение LIGHTSPEED",
            "Сенсор HERO",
            "Вес около 63 граммов",
            "До 25000 DPI",
        ],
    },
    {
        "name": "SteelSeries Rival 5",
        "brand": "SteelSeries",
        "price": Decimal("5990.00"),
        "category": "mouse",
        "description": "Многофункциональная игровая мышь",
        "features": [
            "Оптический сенсор TrueMove Air",
            "9 программируемых кнопок",
            "RGB-подсветка",
            "Проводное подключение",
        ],
    },
    {
        "name": "ASUS ROG Gladius III",
        "brand": "ASUS",
        "price": Decimal("8990.00"),
        "category": "mouse",
        "description": "Игровая мышь с настраиваемыми переключателями",
        "features": [
            "Оптический сенсор до 19000 DPI",
            "Съёмные переключатели",
            "RGB-подсветка Aura Sync",
            "Эргономичный корпус",
        ],
    },

    # SSD
    {
        "name": "Samsung 970 EVO Plus 1TB",
        "brand": "Samsung",
        "price": Decimal("8990.00"),
        "category": "ssd",
        "description": "Быстрый NVMe SSD для операционной системы и приложений",
        "features": [
            "Объём 1 ТБ",
            "Интерфейс PCIe 3.0 x4",
            "Форм-фактор M.2 2280",
            "Технология V-NAND",
        ],
    },
    {
        "name": "Kingston NV2 1TB",
        "brand": "Kingston",
        "price": Decimal("5990.00"),
        "category": "ssd",
        "description": "Доступный NVMe накопитель для домашнего компьютера",
        "features": [
            "Объём 1 ТБ",
            "Интерфейс PCIe 4.0 x4",
            "Форм-фактор M.2 2280",
            "Подходит для ноутбуков и ПК",
        ],
    },
    {
        "name": "WD Black SN770 1TB",
        "brand": "Western Digital",
        "price": Decimal("8990.00"),
        "category": "ssd",
        "description": "Производительный SSD для игр и рабочих приложений",
        "features": [
            "Объём 1 ТБ",
            "Интерфейс PCIe 4.0",
            "Форм-фактор M.2 2280",
            "Поддержка NVMe",
        ],
    },
    {
        "name": "Samsung 990 PRO 2TB",
        "brand": "Samsung",
        "price": Decimal("16990.00"),
        "category": "ssd",
        "description": "Высокопроизводительный накопитель для требовательных задач",
        "features": [
            "Объём 2 ТБ",
            "Интерфейс PCIe 4.0 x4",
            "Форм-фактор M.2 2280",
            "Поддержка NVMe",
        ],
    },
    {
        "name": "Crucial MX500 1TB",
        "brand": "Crucial",
        "price": Decimal("6990.00"),
        "category": "ssd",
        "description": "Надёжный SATA SSD для обновления старого компьютера",
        "features": [
            "Объём 1 ТБ",
            "Интерфейс SATA III",
            "Форм-фактор 2.5 дюйма",
            "Подходит для ноутбуков и ПК",
        ],
    },
]


async def get_or_create_category(session, name: str) -> Category:
    result = await session.execute(
        select(Category).where(Category.name == name)
    )
    category = result.scalar_one_or_none()

    if category is None:
        category = Category(name=name)
        session.add(category)
        await session.flush()

    return category


async def get_or_create_feature(session, name: str) -> Feature:
    result = await session.execute(
        select(Feature).where(Feature.name == name)
    )
    feature = result.scalar_one_or_none()

    if feature is None:
        feature = Feature(name=name)
        session.add(feature)
        await session.flush()

    return feature


async def seed_products():
    async with async_session_maker() as session:
        try:
            created_count = 0
            skipped_count = 0

            for product_data in PRODUCTS_DATA:
                result = await session.execute(
                    select(Product).where(
                        Product.name == product_data["name"]
                    )
                )

                existing_product = result.scalar_one_or_none()

                if existing_product is not None:
                    print(
                        f"[SKIP] Product already exists: "
                        f"{product_data['name']}"
                    )
                    skipped_count += 1
                    continue

                category = await get_or_create_category(
                    session,
                    product_data["category"],
                )

                features = []

                for feature_name in product_data["features"]:
                    feature = await get_or_create_feature(
                        session,
                        feature_name,
                    )
                    features.append(feature)

                product = Product(
                    name=product_data["name"],
                    brand=product_data["brand"],
                    price=product_data["price"],
                    description=product_data["description"],
                    category=category,
                    features=features,
                )

                session.add(product)

                created_count += 1

                print(f"[ADD] Product: {product_data['name']}")

            await session.commit()

            print("\n========== SEED COMPLETED ==========")
            print(f"Created products: {created_count}")
            print(f"Skipped products: {skipped_count}")
            print("====================================")

        except Exception:
            await session.rollback()
            raise


async def main():
    try:
        await seed_products()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
