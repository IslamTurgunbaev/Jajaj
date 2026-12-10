# Система управления автосервисом

Настольное приложение на Python и Tkinter для регистрации клиентов и автомобилей,
оформления заказов, расчёта стоимости, поиска и формирования статистики.

## Запуск

```powershell
python main.py
```

Для запуска тестов:

```powershell
python -m unittest -v test_main.py
```

Данные сохраняются в папке `data` в отдельных CSV-файлах:
`clients.csv`, `cars.csv`, `orders.csv`, `services.csv`, `parts.csv`.
Резервные копии создаются в папке `backups`.
