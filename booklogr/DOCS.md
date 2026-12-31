# BookLogr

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
