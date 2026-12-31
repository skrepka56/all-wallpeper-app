<div align="center">

<img src="native/desktop/icon.png" width="72" alt="Логотип All Wallpeper">

# All Wallpeper

**Обои из [64 коллекций](https://github.com/skrepka56/all-wallpeper) для Windows, Android и Linux**

[Скачать приложение](https://github.com/skrepka56/all-wallpeper-app/releases/latest) · [Установка](#как-установить-обои) · [Авторы изображений](https://github.com/skrepka56/all-wallpeper#все-источники)

</div>

| ![Синие горы](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/DenverCoder1--minimalistic-wallpaper-collection/images/wheazzy-blue_mountains.jpg) | ![Кит на закате](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/DenverCoder1--minimalistic-wallpaper-collection/images/unknown-whale_tail_at_sunset.jpg) | ![Под водой](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/linuxdotexe--nordic-wallpapers/wallpapers/underwater.png) |
| :---: | :---: | :---: |
| Синие горы | Кит на закате | Под водой |

## Скачать

Выберите один файл для своей системы. В приложения уже включены все необходимые компоненты интерфейса. Загрузка архива с обоями не требуется.

| Система | Загрузка | Запуск |
| --- | --- | --- |
| Windows 10 и 11, x64 | [EXE](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.0.0/All-Wallpeper-Windows-x64.exe) | Запустите скачанный файл. Это портативная версия без отдельного установщика. |
| Android 8.0 и новее | [APK](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.0.0/All-Wallpeper-Android.apk) | Откройте APK на телефоне и подтвердите установку. |
| Linux x86_64 | [AppImage](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.0.0/All-Wallpeper-Linux-x86_64.AppImage) | В свойствах файла разрешите его запуск как программы и откройте двойным щелчком. |
| Ubuntu и Debian, amd64 | [DEB](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.0.0/All-Wallpeper-Linux-amd64.deb) | Откройте пакет в менеджере приложений. После установки найдите All Wallpeper в меню. |

[Контрольные суммы SHA-256](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.0.0/SHA256SUMS.txt) · [Сборки и проверки](https://github.com/skrepka56/all-wallpeper-app/actions/workflows/native.yml)

Файл для Windows без подписи Authenticode. APK подписан ключом выпуска 1.0.0. При переходе на сборку с другой подписью Android потребует удалить прежнюю версию. Это может очистить избранное.

## Как установить обои

1. Откройте приложение и выберите коллекцию. Внутри неё можно искать по имени файла. На компьютере доступна сортировка по размеру и названию.
2. Нажмите на изображение для просмотра. Понравившиеся картинки можно добавить в избранное.
3. Нажмите **Установить обои**. На Android выберите главный экран, экран блокировки или оба сразу. Подтвердите замену.

На компьютере приложение сохраняет выбранный фон в каталоге данных All Wallpeper. Оставьте этот файл на месте, чтобы рабочий стол мог читать его после перезагрузки. Смена фона может затронуть сразу несколько мониторов и обе темы оформления.

### Linux

Приложение работает через системные утилиты рабочего стола. Для GNOME, Cinnamon и MATE используется `gsettings`, для KDE Plasma — `plasma-apply-wallpaperimage`, для Xfce — `xfconf-query`. Для AppImage без FUSE можно воспользоваться режимом извлечения.

```sh
chmod +x All-Wallpeper-Linux-x86_64.AppImage
./All-Wallpeper-Linux-x86_64.AppImage --appimage-extract-and-run
```

## Как работает загрузка

Приложение читает список папок ветки `main` и запрашивает перечень файлов только для открытой коллекции. Для превью загружаются отдельные изображения с GitHub. На компьютере на странице шесть карточек, на Android подгружаются видимые карточки. Оригиналы большого размера открываются по нажатию. Для доступа к файлам нужен интернет. Регистрация и токен GitHub не требуются.

- **Windows и Linux** — автоматические превью до 4 МиБ, отдельные файлы до 32 МиБ и 50 мегапикселей. Дисковый кэш до 128 МиБ.
- **Android** — автоматические превью до 3 МиБ, отдельные файлы до 100 МиБ. Размер декодированного изображения зависит от доступной памяти. Кэш до 80 МиБ.
- **Форматы** — JPEG, PNG и WebP. В исходных папках могут встречаться служебные изображения. При временном ограничении GitHub повторите запрос позже.

## Исходники

[Приложение для компьютера](./native/desktop) использует Python и Qt. [Приложение для Android](./native/android) написано на Java и использует системный WallpaperManager. [Каталог](./native/catalog.json) содержит пути, размеры файлов и идентификаторы папок. Сборка и тесты описаны в [GitHub Actions](./.github/workflows/native.yml).

Предыдущая [браузерная версия 0.1.0](https://github.com/skrepka56/all-wallpeper-app/releases/tag/v0.1.0) доступна отдельно. Условия использования обоев указаны в [исходных проектах](https://github.com/skrepka56/all-wallpeper#все-источники).
