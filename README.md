<div align="center">

<img src="native/desktop/icon.png" width="72" alt="Логотип All Wallpeper">

# All Wallpeper

**Обои из [64 коллекций](https://github.com/skrepka56/all-wallpeper) для Windows, Android и Linux**

[Скачать приложение](https://github.com/skrepka56/all-wallpeper-app/releases/latest) · [Установка](#как-установить-обои) · [Авторы изображений](https://github.com/skrepka56/all-wallpeper#все-источники)

</div>

| ![Синие горы](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/DenverCoder1--minimalistic-wallpaper-collection/images/wheazzy-blue_mountains.jpg) | ![Кит на закате](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/DenverCoder1--minimalistic-wallpaper-collection/images/unknown-whale_tail_at_sunset.jpg) | ![Под водой](https://raw.githubusercontent.com/skrepka56/all-wallpeper/main/linuxdotexe--nordic-wallpapers/wallpapers/underwater.png) |
| :---: | :---: | :---: |
| Синие горы | Кит на закате | Под водой |

## Скачать 1.1.0

Выберите один файл для своей системы. В приложения уже включены все необходимые компоненты интерфейса. Загрузка архива с обоями не требуется.

| Система | Загрузка | Запуск |
| --- | --- | --- |
| Windows 10 и 11, x64 | [EXE](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-Windows-x64.exe) | Запустите скачанный файл. Это портативная версия без отдельного установщика. |
| Android 8.0 и новее | [APK](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-Android.apk) | Скачайте APK на телефон. При переходе с 1.0.0 сначала прочитайте примечание ниже. |
| Linux x86_64 | [AppImage](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-Linux-x86_64.AppImage) | В свойствах файла разрешите его запуск как программы и откройте двойным щелчком. |
| Ubuntu и Debian, amd64 | [DEB](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-Linux-amd64.deb) | Откройте пакет в менеджере приложений. После установки найдите All Wallpeper в меню. |

[Контрольные суммы SHA-256](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/SHA256SUMS.txt) · [Сборки и проверки](https://github.com/skrepka56/all-wallpeper-app/actions/workflows/native.yml)

**Android.** Начиная с 1.1.0 у приложения постоянная подпись и идентификатор `app.allwallpeper.gallery`. Новая версия устанавливается рядом с 1.0.0. Избранное автоматически не переносится, поэтому сохраните нужные обои в новой версии перед удалением старой. Для телефона выбирайте APK. Файл AAB предназначен для разработчиков.

**Windows.** В этой версии у EXE нет подписи издателя Authenticode. Браузер или SmartScreen могут показать предупреждение при скачивании и запуске. Если защита сообщает об угрозе, оставьте её включённой и не запускайте файл.

## Проверка загрузки

Релиз проходит проверку ClamAV на GitHub Actions. Каждому из пяти пакетов и файлу SHA256SUMS.txt соответствует подпись OpenPGP с расширением `.asc`. Для проверки скачайте нужный пакет, его подпись и [открытый ключ](https://github.com/skrepka56/all-wallpeper-app/releases/download/v1.1.0/All-Wallpeper-public.asc). Сверьте отпечаток ключа перед проверкой подписи.

- Отпечаток OpenPGP — `E03B05FAC12174E349948CAEC922C4B4C687ADC5`.
- SHA-256 сертификата Android — `fcbe47bd991120042a5cb0725f4efd0c5b5d7450a42145eeee4d5fe0231ae332`.

В Linux перейдите в папку с загрузками. Первая команда выводит отпечаток. Выполните следующие две команды, только если он совпал с опубликованным.

```sh
gpg --show-keys --fingerprint All-Wallpeper-public.asc
gpg --import All-Wallpeper-public.asc
gpg --verify All-Wallpeper-Linux-x86_64.AppImage.asc All-Wallpeper-Linux-x86_64.AppImage
```

Для Windows сравните результат команды PowerShell с опубликованной суммой SHA-256 для EXE.

```powershell
Get-FileHash -Algorithm SHA256 .\All-Wallpeper-Windows-x64.exe
```

Если отпечаток или контрольная сумма не совпадают либо проверка подписи завершается ошибкой, не используйте этот файл. [Как устроена подпись и сборка](./native/SECURITY.md).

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

Для [браузерной версии](./index.html) скачайте файл index.html. В ней избранное хранится локально и отдельно от прежней версии. Условия использования обоев указаны в [исходных проектах](https://github.com/skrepka56/all-wallpeper#все-источники).
