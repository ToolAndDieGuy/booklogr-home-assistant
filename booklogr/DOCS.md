# BookLogr

An unofficial, modified version of [BookLogr](https://github.com/Mozzo1000/booklogr) by Andreas Backström, for Home Assistant.

Start the add-on, then open **Books** in the sidebar.

## Shelves

1. In Books, open **Settings**, then **Fields**.
2. Edit **Shelf** and add your shelves, such as `Living room, top`.
3. Set the shelf when you add or edit a book.

The library page has a search box and a shelf menu. **No shelf yet** lists the books you still have to place.

## Counts, actions and AI apps

These come from the BookLogr integration, which is in the same repository. The README there says how to install it. The add-on
announces itself, so there is nothing to type.

## Who can see it

Everyone who can sign in to your Home Assistant shares one library and can change it. The add-on opens no ports on your network. BookLogr looks up
books at Open Library, or at metadata.booklogr.app when that fails, and covers come from Open Library.

## Backups

The books are in the add-on's own data, so Home Assistant's backups have them when the add-on is included. The add-on stops for a
moment while it's backed up.

## Credit

[BookLogr](https://github.com/Mozzo1000/booklogr) is made by [Andreas Backström](https://github.com/Mozzo1000) and
[its contributors](https://github.com/Mozzo1000/booklogr/graphs/contributors). They did the work that makes this possible.

If you like it, [sponsor BookLogr](https://github.com/sponsors/Mozzo1000), give
[their project](https://github.com/Mozzo1000/booklogr) a star, or [help translate it](https://crowdin.com/project/booklogr).

This is an **unofficial, modified version**. BookLogr's author doesn't make, support or endorse it, so please report problems with it
[here](https://github.com/ToolAndDieGuy/booklogr-home-assistant/issues), not to BookLogr.

The license is [Apache 2.0](https://github.com/ToolAndDieGuy/booklogr-home-assistant/blob/main/LICENSE), like BookLogr.
[NOTICE](https://github.com/ToolAndDieGuy/booklogr-home-assistant/blob/main/NOTICE) says what was changed.
