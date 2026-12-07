# Общий образ Sega CD для мыши и сенсора

[Скачать IPS-патч для первой дорожки](https://raw.githubusercontent.com/ielijah/gh2cotgw/master/sega-cd/patches/Genghis-Khan-II-RU-Public.ips) · [Инструкция по настройке сенсорного ввода](../docs/touch-setup.md)

1. Примените IPS-патч к копии первой дорожки японского диска *Aoki Ookami to Shiroki Mejika: Genchou Hishi* (MODE1/2048) и сохраните результат как `track01.iso`. Контрольные суммы приведены ниже.
2. Положите `track01.iso` рядом с `game.cue` и дорожками `track02.wav`–`track90.wav`. Для запуска в Genesis Plus GX нужен японский BIOS `bios_CD_J.bin`. [CUE, дорожки с русской озвучкой и скрипты Windows](../dub)
3. **Windows.** Для мыши запустите `play-with-mouse.cmd`, для сенсорного экрана — `play-with-touch.cmd`. Храните оба скрипта и файлы `touch-contact.cfg` и `touch-contact.png` рядом с CUE.
4. **Android.** Назовите CUE `Genghis-Khan-II-RU.cue`, объедините папку `RetroArch` из этого каталога с одноимённой папкой во внутренней памяти и откройте CUE в Genesis Plus GX. Если вы обновляете прежнюю Android-сборку, возьмите CUE из шага 2, чтобы его первая запись указывала на `track01.iso`. При первом запуске начните с заставки MEGA-CD. [Готовые настройки портов и сенсора](RetroArch/config)

Касание — **C**, свайп влево — **A**, вправо — **B**. Свайп вверх или вниз прокручивает меню на одно деление. [Руководство на русском](../docs/manuals/manual-ru.md)

| Файл | SHA-256 |
|---|---|
| Исходная первая дорожка (9 979 904 байта) | `be03e0d34e4ca7a0cd5ab26c44440d2e20c8a742623fe8f2e259b3f8f8bc5b29` |
| IPS-патч | `80452951439e2662e593201e682e7340bcc4e0dc2fb0fb4f0596be09967510c3` |
| Готовый `track01.iso` (9 979 904 байт) | `4d367a8c2cf5cd7974825bd804bd01f1190f13471231e5b90f74bb686889fc08` |
