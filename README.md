# BookLogr for Home Assistant

Keep track of the books you own, and which shelf each one is on, in Home Assistant.

This packages [BookLogr](https://github.com/Mozzo1000/booklogr) by Andreas Backström. It isn't made or supported by BookLogr or
Home Assistant. There are two parts:

| Part | What it does |
|---|---|
| The add-on | Runs BookLogr and puts **Books** in the sidebar, with shelves and search |
| The integration | Adds book counts, actions, and tools that let an AI app such as Claude add books from a photo |

You need Home Assistant OS, version 2026.12 or newer.

## Install the add-on

1. Go to **Settings > Add-ons > Add-on store**. Newer versions call add-ons apps.
2. In the menu at the top right, choose **Repositories** and add `https://github.com/ToolAndDieGuy/booklogr-home-assistant`.
3. Open **BookLogr** and choose **Install**. It's built on your machine, which takes a few minutes.
4. Choose **Start**, and turn on **Show in sidebar**.

This doesn't restart Home Assistant.

## Install the integration

1. In HACS, open the menu at the top right and choose **Custom repositories**. Add the same address, with the type **Integration**.
2. Open **BookLogr**, choose **Download**, and restart Home Assistant.
3. Go to **Settings > Devices & services**. BookLogr is under **Discovered**. If it isn't, restart the add-on.

You then have these:

- **Sensors** for all books, to be read, currently reading and read. The first one lists how many are on each shelf.
- **Actions** `booklogr.find_books`, `booklogr.add_book` and `booklogr.move_books`.
- **Tools for AI apps**, described next.

## Add books from photos

The integration works with Home Assistant's own [MCP server](https://www.home-assistant.io/integrations/mcp_server/). It needs
your Home Assistant to be reachable from the internet over HTTPS, and an administrator to sign in.

1. Add the **Model Context Protocol Server** integration, if you don't have it.
2. In your AI app, add a connector with the address `https://<your Home Assistant>/api/mcp/booklogr`.
3. Send a photo of a shelf and say which shelf it is.

The app reads the spines and looks up the ISBNs. BookLogr then checks each one: a misread digit is refused, and so is an ISBN that belongs to
another title. A book you already have isn't added twice. Books without an ISBN can be added by title.

These tools can add, move and remove books.

## Develop

```bash
docker build -t booklogr-addon booklogr
bash tests/start.sh                                             # a throwaway Home Assistant, in containers
docker exec -i test-home python - < tests/end_to_end.py
node tests/page.js                                              # needs Playwright
bash tests/start.sh stop
pip install pytest-homeassistant-custom-component && pytest     # needs Python 3.14
```

To move to a newer BookLogr, change the commit and checksum in `booklogr/Dockerfile`, and make the patch fit.

## License

[Apache 2.0](LICENSE), like BookLogr. [NOTICE](NOTICE) says what was changed.
