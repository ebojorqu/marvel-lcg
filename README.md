The open-source of Marvel LCG digital version on [ITCH](https://irefrixs.itch.io/marvel-lcg)

## Quick Start (macOS / Linux)

After completing the [Install Guide](docs/install_guide.md) setup steps with Python 3.12, run this from the project root:

```sh
python3.12 -m venv .venv && source .venv/bin/activate && python main.py
```

## Documentation

| Guide                                                          | Description                       |
| -------------------------------------------------------------- | --------------------------------- |
| [Install Guide](docs/install_guide.md)                         | How to install and run the game   |
| [How to Play](https://itch.io/t/3763917/how-to-play-this-game) | Game rules and controls           |
| [Card Scripting Guide](docs/card_scripting_guide.md)           | How to write card ability scripts |
| [Engine Architecture](docs/engine_architecture.md)             | Engine internals for developers   |
| [Debug Guide](docs/debug_guide.md)                             | How to debug the game             |
| [Editor Guide](docs/editor_guide.md)                           | How to use the card editor        |

## Security Warning

This game runs Python card scripts, which is not safe.  
Do not install or run any third-party card scripts unless you trust them.

这个游戏会运行用 Python 编写的卡牌脚本，这不安全。  
除非你完全信任，否则不要安装或运行任何第三方的卡牌脚本。

## Snapshot

![](/docs/assets/image-1.jpg)
![](/docs/assets/image-2.jpg)
