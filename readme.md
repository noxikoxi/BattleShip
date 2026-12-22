# BattleShips 

### A game made in pygame, playable on LAN for two players

---

## How to start the game:
- Run `Client.py` twice (once for each player): `python3 Client.py`.
- **Player 1** enters their name and clicks **HOST GAME** (starts the LAN server automatically inside the game and shows the LAN IP to share).
- **Player 2** enters their name, types Player 1's IP (or leaves it blank if playing on the same PC), and clicks **JOIN GAME**.
- *(Optional)* You can still run a dedicated standalone server via `python3 Server.py` and have both players use **JOIN GAME**.

---

## Game Rules
- The objective of the game is to sink all of the opponent's ships; the winner is the player who accomplishes this first.
- Ships cannot be placed adjacent to each other (there must be at least a 1-block gap between them, including diagonal spaces).
- Ship placement is determined randomly.
- Ships can be placed either vertically or horizontally.
- Each player has:
    - 4 ships of length 1.
    - 3 ships of length 2.
    - 2 ships of length 3.
    - 1 ship of length 4.
- Players take turns in the following order:
  - The starting player is chosen at random by the server.
  - The player then selects coordinates on the opponent's map to fire at.
  - After shooting, if the player hits a ship, they take another turn.
  - If the shot hits water, the next player takes their turn.
  - The game ends when one player sinks all of the opponent's ships.

---

## How to Play?
- Launch `Client.py` — everything runs in a single Pygame window (no separate Tkinter popup).
- Enter your captain name and either click **HOST GAME** or enter the host's IP and click **JOIN GAME** (leave IP blank for localhost).
- While waiting for an opponent in the lobby, you can click **REROLL FLEET** to randomize your ship layout.
- The game window displays two grids: **Your Fleet** on the left and **Enemy Waters** on the right.
- On the opponent's grid, cells show the results of your shots:
    - A pale blue circle means the shot hit water (miss).
    - A red cell with a white cross (`X`) means a ship was hit.
    - A dark red bordered cell with a red cross means a ship has been sunk; surrounding cells are automatically marked as clear.
- On your turn, click a cell on **Enemy Waters** to target it (amber highlight), then either click the same cell again, click **SHOOT**, or press `Space` / `Enter` to fire.
- The opponent's latest shot on your board is outlined in gold.
- After the game ends, a victory/defeat summary appears where you can return to the menu to play again or quit (`Q` / `Esc`).

---

## Directory Structure
- `Settings.py` contains settings for the game window and map as well as predefined colors.
- `Server.py` contains the implementation of the Server and Client.
- `Client.py` contains the game implementation and client-server connection logic (Player).
- The `Classes` folder contains the implementations of classes needed for game handling.
- The `Assets` folder contains the ship images.

---

## Implementation

### Classes

The implementation includes the following classes: `Block`, `Button`, `TextInput`, `Player`, `Ship`, `Server`, `Client`, `Game`.
- `Block` is a class that represents a single square on the grid, with semantic states (`water`, `miss`, `auto_clear`, `hit`, `sunk`) and overlay drawing.
- `Button` is a rounded UI button with hover, disabled, and click handling.
- `TextInput` is a single-line Pygame text input widget used in the main menu.
- `Player` is a class representing the player. It stores all ships and includes a method to randomly place (and reroll) them on the grid.
- `Ship` is a class representing a ship with cached scaled/rotated sprites.
- `Server` is the game server implementation responsible for relaying line-delimited TCP messages between players and distributing turns.
- `Client` is the class that handles communication with the server.
- `Game` is the class that manages the UI state machine (`MENU`, `WAITING`, `PLAYING`, `GAME_OVER`) and game logic.

### Key Details
- The `Ship` class keeps track of hits on a ship, allowing the game to determine when it has been sunk.
- The `Player` class keeps track of how many of the opponent's ships have been sunk, which helps determine the game outcome.
- The `Server` acts solely as an intermediary for relaying information between players and distributing turns.
- All game logic is handled on the client-side.
- Grid indexing for both players follows the format [row][column].
- The game ends when the client (player) detects that the number of sunk ships equals the total number of ships. The client sends a *GAME_OVER* message to the server, which forwards it to the other player. The player who receives the *GAME_OVER* message loses.
- The server console displays messages received from players as well as *TURN* messages sent to them.
- The client console shows messages received from the server.

### Client-Server Communication
- Communication is handled via a set of predefined messages:
    - *SHOOT*
    - *SHIP*
    - *WATER*
    - *SHIP_SUNK*
    - *GAME_OVER*
    - *TURN*
    - *READY*
    - *ERROR*
- **SHOOT** indicates a shot; its format is: *SHOOT [row]:[column]*
- **SHIP** indicates a hit on a ship: *SHIP [row]:[column]*
- **WATER** indicates a miss: *WATER [row]:[column]*
- **SHIP_SUNK** means that the hit ship has been sunk:*SHIP_SUNK [row of ship start],[column of ship start]:[ship direction]:[ship length]*
- **GAME_OVER** indicates the end of the game. The player receiving this message from the server loses. Format: *GAME_OVER*
- **TURN** tells the player it's their turn to play. Format: *TURN*
- **READY** signals that the player has received and processed the opponent's name and is ready to start the game.
- **ERROR** indicates that the server encountered an error and is closing the connection, which will also close the clients' games.

#### Notes
- The row in the messages is the actual map index, which is always reduced by 1 (since the grid is indexed from 0, but labels displayed to the user start from 1).
