from __future__ import annotations
import os
import re
import sys
import asyncio
import aiohttp
import ssl
import webbrowser
import time
import ast
import json
import Utils
import ModuleUpdate

try:
    import certifi
except ImportError:
    certifi = None

osu_base_id = 727000000
PERFORMANCE_POINTS_ID = 726999999
REQUEST_SSL = ssl.create_default_context(cafile=certifi.where()) if certifi else True

API_URL = "https://osu.ppy.sh/api/v2/"
TOKEN_URL = "https://osu.ppy.sh/oauth/token"
API_TIMEOUT = 20
POLL_INTERVAL = 3
ERROR_RETRY_INTERVAL = 30
# The API accepts up to 100. Only passes are requested, so retries do not push clears out of the list.
RECENT_SCORE_LIMIT = 50

# Mods refused when "Disable Difficulty Reduction" is on
EASIER_MODS = {'NF', 'EZ', 'HT', 'DC', 'NR', 'RX', 'AP', 'DA'}
MANIA_JUDGEMENTS = ('perfect', 'great', 'good', 'ok', 'meh', 'miss')
# in auto_modes, stands for every mode found among the songs of the run
RUN_MODES = 'run'

# What a user may type -> ruleset name used by the osu! API ('' is the player's default)
API_MODES = {'osu': 'osu', 'std': 'osu', 'standard': 'osu', 'taiko': 'taiko',
             'fruits': 'fruits', 'catch': 'fruits', 'ctb': 'fruits',
             'mania': 'mania', 'o!m': 'mania', '4k': 'mania', '7k': 'mania', '': ''}
# What a user may type -> beatmap modes found in the song data
MANIA_KEY_MODES = {'4k', '7k', 'other'}
SONG_FILTERS = {'osu': {'osu'}, 'std': {'osu'}, 'standard': {'osu'}, 'taiko': {'taiko'},
                'fruits': {'fruits'}, 'catch': {'fruits'}, 'ctb': {'fruits'},
                'mania': MANIA_KEY_MODES, 'o!m': MANIA_KEY_MODES, '4k': {'4k'}, '7k': {'7k'}, 'other': {'other'}}

ModuleUpdate.update()

from NetUtils import ClientStatus
from Utils import async_start
from .Texts import Message, tr
from CommonClient import gui_enabled, logger, get_base_parser, ClientCommandProcessor, \
    CommonContext, server_loop


class OsuApiError(Exception):
    pass


def parse_player_id(text: str) -> str:
    """The player id from a number or a profile URL, empty if there is none"""
    match = re.fullmatch(r"(?:\S*/users/)?(\d+)(?:[/?#]\S*)?", text.strip())
    return match.group(1) if match else ''


class APosuClientCommandProcessor(ClientCommandProcessor):
    ctx: APosuContext

    def _cmd_set_api_key(self, key=""):
        """Sets the Client Secret, generated in the "OAuth" Section of Account Settings"""
        self._cmd_set_client_secret(key)

    def _cmd_set_client_secret(self, key=""):
        """Sets the Client Secret, generated in the "OAuth" Section of Account Settings"""
        if not key.strip():
            self.output("Usage: /set_client_secret <secret>")
            return
        self.ctx.client_secret = key.strip()
        self.ctx.token = ''
        self.output(f"Set to ##################")

    def _cmd_set_client_id(self, client_id=""):
        """Sets the Client ID, generated in the "OAuth" Section of Account Settings"""
        if not client_id.strip().isdigit():
            self.output("The Client ID is a number, shown next to your OAuth application.")
            return
        self.ctx.client_id = client_id.strip()
        self.ctx.token = ''
        self.output(f"Set to {self.ctx.client_id}")

    def _cmd_set_player_id(self, player_id=""):
        """Sets the player's user ID. The profile URL is also accepted."""
        parsed = parse_player_id(player_id)
        if not parsed:
            self.output("The Player ID is the number in your profile URL: https://osu.ppy.sh/users/<number>")
            return
        self.ctx.player_id = parsed
        self.output(f"Set to {self.ctx.player_id}")

    def _cmd_save_keys(self):
        """Saves the player's current IDs. They are loaded automatically at the next start."""
        if self.ctx.save_credentials():
            self.output("Saved Current Keys. The Client Secret is stored as plain text on this computer.")
        else:
            self.output("Set your Client ID, Client Secret and Player ID first.")

    def _cmd_load_keys(self):
        """loads the player's previously saved IDs"""
        self.output("Loaded Previous Keys" if self.ctx.load_credentials() else "No saved keys found.")

    def _cmd_save_settings(self):
        """Saves the player's current settings. Doesn't include API keys or IDs."""
        self.ctx.save_settings()
        self.output("Saved Auto Tracking, Auto Download, and Download Type Settings.")

    def _cmd_load_settings(self):
        """Loads the player's previously saved settings. Doesn't include API keys or IDs."""
        self.output("Loaded Previous Settings" if self.ctx.load_settings() else "No saved settings found.")

    def _cmd_save_all(self):
        """Saves both the player's current IDs, and their settings."""
        self._cmd_save_keys()
        self._cmd_save_settings()

    def _cmd_load_all(self):
        """loads the player's previously saved IDs, and their settings."""
        self._cmd_load_keys()
        self._cmd_load_settings()

    def _cmd_songs(self, mode=''):
        """Display all songs in logic. Opionally filter for a mode (osu, taiko, catch, mania, 4k, 7k)"""
        if not self._is_connected():
            return
        mode = mode.lower()
        if mode and mode not in SONG_FILTERS:
            self.output("Valid modes are osu, taiko, catch, mania, 4k and 7k.")
            return
        indexes = get_available_ids(self.ctx, mode)
        self.output(f"You Have {count_item(self.ctx, PERFORMANCE_POINTS_ID)} Performance Points, "
                    f"you need {self.ctx.preformance_points_needed} to unlock your goal.")
        self.output(f"You currently have {len(indexes)} {mode+' ' if mode else ''}songs in Logic")
        for i in indexes:
            song = list(self.ctx.pairs.keys())[i]
            self.output(describe_song(self.ctx, song))

    def _cmd_all_songs(self):
        """Displays all songs included in current generation."""
        if not self._is_connected():
            return
        played_songs = get_played_songs(self.ctx)
        self.output(f"You have played {len(played_songs)}/{len(self.ctx.pairs) - 1} songs")
        for song in self.ctx.pairs:
            self.output(f"{describe_song(self.ctx, song)}{' (passed)' if song in played_songs else ''}")

    def _cmd_update(self, mode=''):
        """Gets the player's recent passes, in a given gamemode or their set default"""
        if mode.lower() not in API_MODES:
            self.output('Please input a valid mode. Valid modes are Standard, Catch, Taiko, and Mania.')
            return
        async_start(get_last_scores(self.ctx, API_MODES[mode.lower()], self.ctx.announce))

    def _cmd_download(self, number=''):
        """Downloads the given song number in '/songs'. Also Accepts "Next", "Victory", and any mode."""
        index = self._resolve_song(number)
        if index is None:
            return
        song = list(self.ctx.pairs.keys())[index]
        async_start(download_song(self.ctx, self.ctx.pairs[song], self.ctx.announce))

    def _cmd_auto_track(self, mode=''):
        """Toggles Auto Tracking for the Given Mode (or "All"). Supports Multiple Modes."""
        if not self.ctx.has_credentials():
            self.output('Please set your Client ID, Client Secret, and Player ID')
            return
        mode = mode.lower()
        if mode == 'all':
            self.ctx.auto_modes = ['osu', 'fruits', 'taiko', 'mania']
            self.output('Auto Tracking Enabled for all modes')
            return
        if mode not in API_MODES:
            self.output('Please Supply a Valid Mode')
            return
        api_mode = API_MODES[mode]
        if RUN_MODES in self.ctx.auto_modes and self.ctx.pairs:
            self.ctx.auto_modes = tracked_modes(self.ctx)
        label = f" for {mode}" if mode else " for your default mode"
        if api_mode in self.ctx.auto_modes:
            self.ctx.auto_modes.remove(api_mode)
            self.output(f'Auto Tracking Disabled{label}')
        else:
            self.ctx.auto_modes.append(api_mode)
            self.output(f'Auto Tracking Enabled{label}')

    def _cmd_auto_download(self):
        """Toggles Auto Downloads when Auto Tracking"""
        self.ctx.auto_download = not self.ctx.auto_download
        self.output(f"Toggled Auto Downloading {'On' if self.ctx.auto_download else 'Off'}")

    def _cmd_download_type(self, download_type=''):
        """Sets Download type. Valid Options are 'Direct' and 'Mirror'"""
        if download_type.lower() not in ('direct', 'mirror'):
            self.output('Please Use Either "Direct" or "Mirror"')
            return
        self.ctx.download_type = download_type.lower()
        self.output(f'Download type set to "{self.ctx.download_type.capitalize()}"')

    def _cmd_check_diff(self, number=''):
        """Outputs the difficulties of a given song number which send checks."""
        index = self._resolve_song(number)
        if index is None:
            return
        song = list(self.ctx.pairs.keys())[index]
        async_start(show_difficulties(self.ctx, self.ctx.pairs[song], self.output))

    def _is_connected(self) -> bool:
        if not self.ctx.pairs:
            self.output("Connect to your slot first.")
            return False
        return True

    def _resolve_song(self, number) -> int | None:
        """Turns "next", a mode, "victory" or a song number into an index of ctx.pairs"""
        if not self._is_connected():
            return None
        number = str(number).lower()
        if number == 'next' or number in SONG_FILTERS:
            mode = '' if number == 'next' else number
            in_logic = get_available_ids(self.ctx, mode)
            if not in_logic:
                self.output(f"You have no {mode + ' ' if mode else ''}songs to download")
                return None
            return in_logic[0]
        if number in ('victory', '0'):
            return -1
        if not number.isdigit():
            self.output("Please Give a Number, 'next' or 'Victory'")
            return None
        if not 1 <= int(number) <= len(self.ctx.pairs) - 1:
            self.output("Use the Song Numbers in '/songs' (Not the IDs)")
            return None
        return int(number) - 1


class APosuContext(CommonContext):
    command_processor = APosuClientCommandProcessor
    game = "osu!"
    items_handling = 0b111  # full remote
    want_slot_data = True

    def __init__(self, server_address, password):
        super(APosuContext, self).__init__(server_address, password)
        self.pairs: dict = {}
        self.seen_scores: set = set()
        self.session_key = None
        self.auto_modes: list[str] = []
        self.auto_download: bool = False
        self.download_type: str = 'direct'
        self.client_id: str = ''
        self.client_secret: str = ''
        self.player_id: str = ''
        self.token: str = ''
        self.token_expires: float = 0
        self.last_api_error: str = ''
        self.last_check: float = 0
        self.last_event: str = ''
        self.downloading: set = set()
        self.slot_name: str = ''
        self.opened_songs: set = set()
        self.new_baseline: int | None = None
        self.refusal = ''
        self.sent_password = False
        self.known_key: str = ''
        self.known_count: int = 0
        self.disable_difficulty_reduction: bool = False
        self.difficulty_sync = 0
        self.minimum_grade = 0
        self.disallow_converts = False
        self.preformance_points_needed = 9999

        self.config_path = self.ensure_path("config")
        self.settings_path = self.ensure_path("settings")
        self.known_items_path = self.ensure_path("known_items.json")

    def ensure_path(self, *segments: str):
        """
        Resolves a file path in the Archipelago user data directory (guaranteed
        to be writable), recursively creating any missing intermediate
        directories if needed.
        """
        target_dir = Utils.user_path("APosu", *segments[:-1])
        os.makedirs(target_dir, exist_ok=True)

        return os.path.join(target_dir, segments[-1])

    def announce(self, text: str) -> None:
        """A message about the player's own songs, also shown under the song list"""
        self.last_event = Message(f"{time.strftime('%H:%M')}  {text}", getattr(text, 'level', 'info'))
        logger.info(text)

    def has_credentials(self) -> bool:
        return bool(self.client_id and self.client_secret and self.player_id)

    def save_credentials(self) -> bool:
        if not self.has_credentials():
            return False
        # only readable by the current user (no effect on Windows)
        handle = os.open(self.config_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(handle, 'w') as f:
            f.write(f"{self.client_secret} {self.client_id} {self.player_id} ")
        return True

    def load_credentials(self) -> bool:
        try:
            with open(self.config_path, 'r') as f:
                data = f.read().split()
        except OSError:
            return False
        if len(data) != 3:
            return False
        self.client_secret, self.client_id, self.player_id = data
        self.token = ''
        return True

    def save_settings(self) -> None:
        with open(self.settings_path, 'w') as f:
            for info in [self.auto_modes, self.auto_download, self.download_type, self.slot_name]:
                f.write(str(info))
                f.write("\t")

    def load_settings(self) -> bool:
        try:
            with open(self.settings_path, 'r') as f:
                data = f.read().split("\t")
            auto_modes, auto_download = ast.literal_eval(data[0]), ast.literal_eval(data[1])
            download_type = data[2]
        except (OSError, ValueError, SyntaxError, IndexError):
            return False
        self.auto_modes, self.auto_download, self.download_type = list(auto_modes), bool(auto_download), download_type
        self.slot_name = data[3] if len(data) > 3 else ''
        return True

    @property
    def has_form(self) -> bool:
        """Whether the window has the connection form, so nothing needs to be asked in the command box"""
        return hasattr(getattr(self, 'ui', None), 'songs_view')

    def refuse(self, reason: str) -> None:
        """Says why the player could not join where they are looking, and closes the connection"""
        self.refusal = reason
        self.disconnected_intentionally = True
        self.announce(Message(reason, 'error'))
        # not awaited: this runs inside the connection's own task
        async_start(self.disconnect())

    def event_invalid_slot(self):
        self.refuse(tr("Nobody is called {name} in this game. Check the name (capitals count).", name=self.auth))

    def event_invalid_game(self):
        self.refuse(tr("{name} is not an osu! player in this game.", name=self.auth))

    def handle_connection_loss(self, msg: str) -> None:
        super().handle_connection_loss(msg)
        if not self.pairs:
            self.refusal = tr("Could not connect. Check the address and the port.")

    async def server_auth(self, password_requested: bool = False):
        if password_requested and not self.password:
            # waiting for the command box here would block the form's Connect button for good
            if self.has_form:
                self.refuse(tr("Wrong room password.") if self.sent_password
                            else tr("This room needs a password."))
                return
            await super(APosuContext, self).server_auth(password_requested)
        if self.has_form and not (self.auth or self.username):
            if not self.slot_name:
                self.refuse(tr("Fill in the server address and your name."))
                return
            self.username = self.slot_name
        await self.get_username()
        self.sent_password = bool(self.password)
        await self.send_connect()

    @property
    def endpoints(self):
        if self.server:
            return [self.server]
        else:
            return []

    def reset_server_state(self):
        super().reset_server_state()
        self.pairs = {}

    def on_package(self, cmd: str, args: dict):
        if cmd == "RoomInfo":
            # Reconnecting to the same slot keeps unsent checks, joining another one must not replay them
            session_key = (args.get("seed_name"), self.auth)
            if session_key != self.session_key:
                self.session_key = session_key
                self.locations_checked.clear()
                self.seen_scores.clear()
                self.finished_game = False
        if cmd == "Connected":
            self.refusal = ''
            slot_data = args.get('slot_data', None)
            if slot_data:
                self.pairs = slot_data.get('Pairs', {})
                self.preformance_points_needed = slot_data.get('PreformancePointsNeeded', 9999)
                self.disable_difficulty_reduction = slot_data.get('DisableDifficultyReduction', False)
                self.difficulty_sync = slot_data.get('DifficultySync', 0)
                self.minimum_grade = slot_data.get('MinimumGrade', 0)
                self.disallow_converts = slot_data.get('DisallowConverts', False)
            if not self.has_credentials():
                logger.info(tr("Set up your osu! account in the Settings tab (or with /set_client_id)."))
            elif self.auto_modes:
                logger.info(tr("Keys loaded. Auto tracking is on."))
            else:
                logger.info(tr("Keys loaded. Auto tracking is off."))

    def make_gui(self):
        try:
            from .Gui import OsuManager
        except ImportError:
            logger.warning("The song list and settings tabs need a newer Archipelago. Commands still work.",
                           exc_info=True)
            from kvui import GameManager

            class OsuManager(GameManager):
                logging_pairs = [("Client", "Archipelago")]
                base_title = "Archipelago osu! Client"
        return OsuManager

    def run_gui(self):
        """Import kivy UI system and start running it as self.ui_task."""
        self.ui = self.make_gui()(self)
        self.ui_task = asyncio.create_task(self.ui.async_run(), name="UI")


def count_item(ctx, code) -> int:
    current = 0
    for item in ctx.items_received:
        if item.item == code:
            current += 1
    return current


def get_remaining_locations(ctx, song_index: int) -> list[int]:
    """Locations of a song which are not checked yet, including checks still on their way to the server"""
    first = osu_base_id + 2 * song_index
    return [location for location in (first, first + 1)
            if location in ctx.missing_locations and location not in ctx.locations_checked]


def get_available_ids(ctx, mode=''):
    # Gets the Index of each Song the player has but has not played
    incomplete_items = []
    for item in ctx.items_received:
        song_index = item.item - osu_base_id
        if song_index >= 0 and song_index not in incomplete_items and get_remaining_locations(ctx, song_index):
            incomplete_items.append(song_index)
    incomplete_items.sort()
    if count_item(ctx, PERFORMANCE_POINTS_ID) >= ctx.preformance_points_needed:
        incomplete_items.insert(0, -1)

    if not mode:
        return incomplete_items
    return [beatmapset for beatmapset in incomplete_items if check_for_mode(ctx, beatmapset, mode)]


def counted_beatmaps(ctx, beatmapset) -> list[dict]:
    """The difficulties of a set which are able to send checks"""
    if ctx.difficulty_sync:
        synced = [beatmap for beatmap in beatmapset['beatmaps'] if beatmap['id'] in beatmapset.get('diffs', [])]
        if synced:
            return synced
    return beatmapset['beatmaps']


def check_for_mode(ctx, beatmapset, mode):
    song = list(ctx.pairs.keys())[beatmapset]
    return any(beatmap['mode'] in SONG_FILTERS[mode] for beatmap in counted_beatmaps(ctx, ctx.pairs[song]))


def format_difficulties(ctx, beatmapset) -> str:
    ratings: dict[str, list[float]] = {}
    for beatmap in counted_beatmaps(ctx, beatmapset):
        mode = 'catch' if beatmap['mode'] == 'fruits' else beatmap['mode']
        ratings.setdefault(mode, []).append(beatmap['sr'])
    parts = []
    for mode, stars in ratings.items():
        stars.sort()
        if len(stars) == 1:
            text = f"{stars[0]:.2f}"
        elif ctx.difficulty_sync and len(stars) <= 3:
            text = ", ".join(f"{star:.2f}" for star in stars)
        else:
            text = f"{stars[0]:.2f}-{stars[-1]:.2f}"
        parts.append(f"{mode} {text}*")
    return " | ".join(parts)


def describe_song(ctx, song: str) -> str:
    beatmapset = ctx.pairs[song]
    return (f"{song}: {beatmapset['artist']} - {beatmapset['title']} (ID: {beatmapset['id']}) "
            f"[{format_difficulties(ctx, beatmapset)}]")


async def request_json(method: str, url: str, **kwargs):
    """Returns (status, decoded body). Network problems are raised as OsuApiError."""
    async def run():
        async with aiohttp.request(method, url, ssl=REQUEST_SSL, **kwargs) as response:
            if response.status != 200:
                return response.status, None
            return response.status, await response.json()

    try:
        return await asyncio.wait_for(run(), API_TIMEOUT)
    except (aiohttp.ClientError, asyncio.TimeoutError, OSError, ValueError) as error:
        raise OsuApiError(tr("Could not reach the osu! servers ({error}).", error=type(error).__name__)) from error


async def get_token(ctx) -> str:
    if not ctx.client_id or not ctx.client_secret:
        raise OsuApiError(tr("Please set your Client ID and Client Secret."))
    status, data = await request_json(
        "POST", TOKEN_URL, headers={"Accept": "application/json"},
        data={"client_id": ctx.client_id, "client_secret": ctx.client_secret,
              "grant_type": "client_credentials", "scope": "public"})
    if status != 200 or not data or 'access_token' not in data:
        raise OsuApiError(tr("osu! refused to log in (HTTP {status}). Check your Client ID and Client Secret.", status=status))
    ctx.token = data['access_token']
    # renew a minute early
    ctx.token_expires = time.monotonic() + data.get('expires_in', 86400) - 60
    return ctx.token


async def api_get(ctx, path: str, params: dict | None = None):
    """GET on the osu! API, renewing the token when it has expired"""
    for attempt in range(2):
        if not ctx.token or time.monotonic() >= ctx.token_expires:
            await get_token(ctx)
        headers = {"Accept": "application/json", "Authorization": f"Bearer {ctx.token}",
                   "x-api-version": "20240529"}
        status, data = await request_json("GET", API_URL + path, params=params, headers=headers)
        if status == 200:
            return data
        if status != 401:
            break
        ctx.token = ''
    if status == 404:
        raise OsuApiError(tr("osu! did not find this. Check your Player ID."))
    if status == 429:
        raise OsuApiError(tr("Too many requests to osu!, waiting before trying again."))
    raise OsuApiError(tr("The osu! API answered with an error (HTTP {status}).", status=status))


async def show_difficulties(ctx, beatmapset, output_function):
    names = {}
    try:
        data = await api_get(ctx, f"beatmapsets/{beatmapset['id']}")
        names = {beatmap['id']: beatmap['version'] for beatmap in data['beatmaps']}
    except OsuApiError as error:
        output_function(f"{error} Showing star ratings only.")
    for beatmap in sorted(counted_beatmaps(ctx, beatmapset), key=lambda b: (b['mode'], b['sr'])):
        name = names.get(beatmap['id'], f"Difficulty {beatmap['id']}")
        output_function(f"{name} - {beatmap['sr']:.2f}* ({beatmap['mode']}) https://osu.ppy.sh/b/{beatmap['id']}")
    if not ctx.difficulty_sync:
        output_function("Difficulty sync is off: any difficulty of this set sends the check.")


async def download_song(ctx: APosuContext, beatmapset: dict, output_function=logger.info):
    label = f"{beatmapset['artist']} - {beatmapset['title']}"
    page = f"https://osu.ppy.sh/beatmapsets/{beatmapset['id']}"
    if ctx.download_type == 'direct':
        diffs = beatmapset.get('diffs') or [beatmap['id'] for beatmap in beatmapset.get('beatmaps', [])]
        if not diffs:
            output_function(Message(tr("Please download {label} from {page}", label=label, page=page), "warning"))
            return
        output_function(tr("Opening in osu!direct (nothing happens? use the mirror): {label}", label=label))
        ctx.opened_songs.add(beatmapset['id'])
        webbrowser.open(f"osu://b/{diffs[0]}")
        return

    if beatmapset['id'] in ctx.downloading:
        output_function(tr("Already downloading {label}", label=label))
        return
    ctx.downloading.add(beatmapset['id'])
    output_function(tr("Downloading {label}", label=label))
    try:
        async with aiohttp.request("GET", f"https://beatconnect.io/b/{beatmapset['id']}", ssl=REQUEST_SSL) as req:
            if req.status != 200:
                output_function(Message(tr("Download failed (HTTP {status}). Get the map from {page}",
                                           status=req.status, page=page), "error"))
                return
            total_bytes = int(req.headers.get('Content-Length') or 0)
            chunks = []
            downloaded_bytes = 0
            last_print_time = time.time()
            async for chunk in req.content.iter_any():
                chunks.append(chunk)
                downloaded_bytes += len(chunk)
                if time.time() - last_print_time >= 1:
                    total = f" / {total_bytes / 1024 ** 2:.2f}MB" if total_bytes else ""
                    output_function(tr("Downloaded: {amount}", amount=f"{downloaded_bytes / 1024 ** 2:.2f}MB{total}"))
                    last_print_time = time.time()
        content = b"".join(chunks)
        # an .osz file is a zip archive, anything else is an error page from the mirror
        if not content.startswith(b"PK"):
            output_function(Message(tr("The mirror did not send a beatmap. Get the map from {page}", page=page), "error"))
            return
        name = f"{beatmapset['id']} {beatmapset['artist']} - {beatmapset['title']}.osz"
        filename = "".join(i for i in name if i not in "\\/:*?<>|\"" and i.isprintable())
        file_path = ctx.ensure_path(filename)
        with open(file_path, 'wb') as f:
            f.write(content)
        output_function(Message(tr("Opening {filename}...", filename=filename), "success"))
        ctx.opened_songs.add(beatmapset['id'])
        Utils.open_file(file_path)
    except Exception as e:
        output_function(Message(tr("An error occurred: {error}. Get the map from {page}", error=repr(e), page=page), "error"))
    finally:
        ctx.downloading.discard(beatmapset['id'])


def run_modes(ctx) -> list[str]:
    """The osu! API modes needed to see every song of the run"""
    found = {beatmap['mode'] for beatmapset in ctx.pairs.values() for beatmap in counted_beatmaps(ctx, beatmapset)}
    return [mode for mode, keys in (('osu', {'osu'}), ('taiko', {'taiko'}), ('fruits', {'fruits'}),
                                    ('mania', MANIA_KEY_MODES)) if found & keys]


def tracked_modes(ctx) -> list[str]:
    modes = [mode for mode in ctx.auto_modes if mode != RUN_MODES]
    if RUN_MODES in ctx.auto_modes:
        modes += [mode for mode in run_modes(ctx) if mode not in modes]
    return modes


def connect_to(ctx, address: str, name: str, password: str = '') -> None:
    """Connects without asking for the slot name in the command box, and remembers the name"""
    ctx.slot_name = name
    ctx.refusal, ctx.sent_password = '', False
    ctx.save_settings()

    async def connect():
        await ctx.disconnect()
        ctx.username, ctx.auth, ctx.password = name, None, password or None
        await ctx.connect(address)

    async_start(connect())


def update_known_items(ctx) -> None:
    """Remembers what the player already had, so that songs unlocked since then can be pointed out"""
    if not is_ready(ctx) or ctx.session_key is None:
        return
    key = f"{ctx.session_key[0]}:{ctx.session_key[1]}"
    count = len(ctx.items_received)
    if key == ctx.known_key and count == ctx.known_count:
        return
    try:
        with open(ctx.known_items_path, encoding='utf-8') as f:
            known = json.load(f)
    except (OSError, ValueError):
        known = {}
    if key != ctx.known_key:
        ctx.new_baseline = min(known.get(key, count), count)
        ctx.known_key = key
        ctx.opened_songs.clear()
    ctx.known_count = count
    known[key] = count
    with open(ctx.known_items_path, 'w', encoding='utf-8') as f:
        json.dump(known, f)


def item_origin(ctx, item) -> tuple[str, str]:
    """("start" | "self" | "player", name of the player)"""
    if item.location == -2:
        return 'start', ''
    if item.player == getattr(ctx, 'slot', None):
        return 'self', ''
    return 'player', getattr(ctx, 'player_names', {}).get(item.player, '?')


def song_rows(ctx, view: str = 'play', mode: str = '') -> list[dict]:
    """
    The songs for the song list. view is "play" (unlocked and not cleared), "done" or "all".
    The goal song comes first.
    """
    unlocked = {}
    for position, item in enumerate(ctx.items_received):
        unlocked.setdefault(item.item - osu_base_id, (position, item))
    baseline = getattr(ctx, 'new_baseline', None)
    opened = getattr(ctx, 'opened_songs', set())
    rows = []
    for index, (song, beatmapset) in enumerate(ctx.pairs.items()):
        goal = song == "Victory"
        if goal:
            if ctx.finished_game:
                status = 'done'
            else:
                have = count_item(ctx, PERFORMANCE_POINTS_ID)
                status = 'play' if have >= ctx.preformance_points_needed else 'locked'
        elif not get_remaining_locations(ctx, index):
            status = 'done'
        else:
            status = 'play' if index in unlocked else 'locked'
        if view != 'all' and status != view:
            continue
        if mode and not check_for_mode(ctx, index, mode):
            continue
        position, item = (-1, None) if goal else unlocked.get(index, (-1, None))
        new = (status == 'play' and baseline is not None and position >= baseline
               and beatmapset['id'] not in opened)
        ratings = {}
        for beatmap in counted_beatmaps(ctx, beatmapset):
            ratings.setdefault(beatmap['mode'], []).append(beatmap['sr'])
        rows.append({"index": index, "song": "Goal" if goal else song, "goal": goal, "status": status,
                     "id": beatmapset['id'], "new": new, "position": position,
                     "origin": item_origin(ctx, item) if item else None,
                     "ratings": {key: sorted(stars) for key, stars in ratings.items()},
                     "artist": beatmapset['artist'], "title": beatmapset['title'],
                     "difficulties": format_difficulties(ctx, beatmapset),
                     "modes": {beatmap['mode'] for beatmap in counted_beatmaps(ctx, beatmapset)}})
    rows.sort(key=lambda row: not row["goal"])
    return rows


def is_ready(ctx) -> bool:
    """Scores can only be judged once the server has told us what we own"""
    return bool(ctx.server and ctx.slot is not None and ctx.pairs and ctx.items_received)


async def get_last_scores(ctx, mode='', output_function=logger.info, quiet=False) -> bool:
    """
    Sends checks for the player's recent passes. Returns False if osu! could not be read.
    With quiet (auto tracking), repeated messages are left out.
    """
    if not ctx.player_id:
        output_function(Message(tr('Set a Player ID'), 'warning'))
        return False
    if not is_ready(ctx):
        if not quiet:
            output_function(Message(tr('Connect to your slot first. Your plays are kept by osu! until then.'), 'warning'))
        return True
    params = {"include_fails": 0, "limit": RECENT_SCORE_LIMIT}
    # Add Mode to request, otherwise it will use the user's default
    if mode:
        params["mode"] = mode
    try:
        score_list = await api_get(ctx, f"users/{ctx.player_id}/scores/recent", params)
    except OsuApiError as error:
        if not quiet or str(error) != ctx.last_api_error:
            output_function(Message(str(error), 'error'))
        ctx.last_api_error = str(error)
        return False
    if ctx.last_api_error:
        ctx.last_api_error = ''
        output_function(Message(tr("Connection to osu! restored."), "success"))
    ctx.last_check = time.monotonic()
    # the connection may have dropped while waiting for osu!
    if not is_ready(ctx):
        return True

    new_scores = [score for score in score_list
                  if (score['ended_at'], score.get('beatmap_id')) not in ctx.seen_scores]
    if not new_scores:
        if not quiet:
            output_function(tr("No new plays found." if score_list else "No plays found. Check the game mode."))
        return True
    sent = False
    matched = False
    for score in reversed(new_scores):  # oldest first
        ctx.seen_scores.add((score['ended_at'], score.get('beatmap_id')))
        matched = matched or find_song(ctx, score) is not None
        sent = check_location(ctx, score, output_function) or sent
    if not matched and not quiet:
        output_function(tr("None of your new plays are on a song of this run."))
    # one download, however many songs were cleared at once
    if sent and ctx.auto_download:
        in_logic = get_available_ids(ctx)
        if in_logic:
            song = list(ctx.pairs.keys())[in_logic[0]]
            async_start(download_song(ctx, ctx.pairs[song], output_function))
    return True

# calculates the grade of a score with the ability to differentiate between stable and lazer scores
def calculate_grade(score):
    acc = float(score['accuracy'])
    gamemode = int(score['ruleset_id'])

    # if the score has 100% accuracy, then it is an SS no matter gamemode or grading system
    # skip the rest of the checks
    if acc == 1:
        return 'X'

    # if this score has the Classic mod enabled or if it has a legacy id, then we assume it is a stable score
    elif any(mod['acronym'] == 'CL' for mod in score['mods']) or score['legacy_score_id']:
        if gamemode == 0 or gamemode == 1:  # osu!standard or osu!taiko
            # for some reason these statistics are missing if you get 0 of any of these,
            # so we have to check if they exist before we try to get them
            miss_count = int(score['statistics'].get('miss', 0) or 0)
            num_300s = int(score['statistics'].get('great', 0) or 0)
            num_100s = int(score['statistics'].get('ok', 0) or 0)
            num_50s = int(score['statistics'].get('meh', 0) or 0)
            total_judgements = miss_count + num_300s + num_100s + num_50s
            percent_300s = num_300s / total_judgements
            precent_50s = num_50s / (num_300s + num_100s + num_50s)
            if miss_count == 0:
                if percent_300s > 0.9 and precent_50s <= 0.01: return 'S'
                if percent_300s > 0.8: return 'A'
                if percent_300s > 0.7: return 'B'
                if percent_300s > 0.6: return 'C'
                return 'D'
            else:
                if percent_300s > 0.9: return 'A'
                if percent_300s > 0.8: return 'B'
                if percent_300s > 0.6: return 'C'
                return 'D'
        elif gamemode == 2:  # osu!catch
            if acc > 0.98: return 'S'
            if acc > 0.94: return 'A'
            if acc > 0.9: return 'B'
            if acc > 0.85: return 'C'
            return 'D'
        elif gamemode == 3:  # osu!mania
            # Mania's Accuracy with classic mod is different from stable, so we have to do it manually
            mania_total = 300 * score['statistics'].get('perfect', 0)  # Perfects are worth 305 with classic mod
            mania_total += 300 * score['statistics'].get('great', 0)
            mania_total += 200 * score['statistics'].get('good', 0)
            mania_total += 100 * score['statistics'].get('ok', 0)
            mania_total += 50 * score['statistics'].get('meh', 0)
            mania_total += 0 * score['statistics'].get('miss', 0)
            # only count hit judgements, lazer also reports other statistics such as ignore_hit
            judgements = sum(score['statistics'].get(key, 0) for key in MANIA_JUDGEMENTS)
            mania_acc = mania_total / (judgements * 300)  # This is also out of 305 on laser
            if mania_acc > 0.95: return 'S'
            if mania_acc > 0.9: return 'A'
            if mania_acc > 0.8: return 'B'
            if mania_acc > 0.7: return 'C'
            return 'D'
    # if it is a lazer score, then the API did all the work for us
    else:
        return score['rank'].replace('XH', 'X').replace('SH', 'S')  # remove hidden and flashlight from the grade


def get_played_ids(ctx):
    # Gets the Index of each Song the player has played
    played_items = []
    for item in ctx.items_received:
        song_index = item.item - osu_base_id
        location_id = (song_index * 2) + osu_base_id
        if location_id < osu_base_id: continue
        if (location_id not in ctx.missing_locations and location_id + 1 not in ctx.missing_locations) and song_index not in played_items:
            played_items.append(song_index)
    played_items.sort()
    return played_items


def get_played_songs(ctx):
    # Gets the Song value of each Song the player has played
    played_ids = get_played_ids(ctx)
    played_songs = []
    for played in played_ids:
        played_songs.append(list(ctx.pairs.keys())[played])
    return played_songs


def find_song(ctx, score) -> str | None:
    for song in ctx.pairs:
        if ctx.pairs[song]['id'] == score['beatmapset']['id']:
            return song
    return None


def check_location(ctx, score, output_function) -> bool:
    """Sends the checks or the goal earned by a score. Returns True if something was sent."""
    if not score['passed']:
        return False
    song = find_song(ctx, score)
    if song is None:
        return False
    title = f"{score['beatmapset']['title']} [{score['beatmap']['version']}]"

    def say(text: str, level: str = 'warning', **values) -> None:
        output_function(Message(tr(text, title=title, **values), level))
    song_index = list(ctx.pairs.keys()).index(song)

    locations = []
    if song == "Victory":
        if ctx.finished_game:
            return False
        if count_item(ctx, PERFORMANCE_POINTS_ID) < ctx.preformance_points_needed:
            say("{title}: you don't have enough Performance Points yet.")
            return False
    else:
        if not count_item(ctx, osu_base_id + song_index):
            say("{title}: you don't have this song ({song}) unlocked.", song=song)
            return False
        locations = get_remaining_locations(ctx, song_index)
        if not locations:
            return False  # already cleared

    if ctx.disable_difficulty_reduction and any(mod['acronym'] in EASIER_MODS for mod in score['mods']):
        say("{title}: your settings do not allow difficulty reduction mods.")
        return False
    if ctx.minimum_grade:
        grade = calculate_grade(score)
        grades = ['X', 'S', 'A', 'B', 'C', 'D']
        if grades.index(grade) >= ctx.minimum_grade:
            required_grade = 'SS' if grades[ctx.minimum_grade - 1] == 'X' else grades[ctx.minimum_grade - 1]
            say("{title}: grade too low, you need at least {grade}.", grade=required_grade)
            return False
    # check for the correct diff
    if ctx.difficulty_sync and score['beatmap_id'] not in ctx.pairs[song]['diffs']:
        say("{title}: wrong difficulty. The ones that count: {difficulties}",
            difficulties=format_difficulties(ctx, ctx.pairs[song]))
        return False
    # check for converts
    if ctx.disallow_converts:
        # Find the diff that was played
        for beatmap in ctx.pairs[song]['beatmaps']:
            if beatmap['id'] == score['beatmap_id']:
                # Only Standard maps can be converted
                if score['ruleset_id'] != 0 and beatmap['mode'] == 'osu':
                    say("{title}: your settings do not allow converts.")
                    return False

    # CommonClient sends these again after a reconnect, so a check is never lost
    if song == "Victory":
        ctx.finished_game = True
        say("{title}: goal complete!", 'success')
        asyncio.create_task(ctx.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}]))
    else:
        ctx.locations_checked.update(locations)
        say("{title}: {song} cleared!", 'success', song=song)
        asyncio.create_task(ctx.send_msgs([{"cmd": 'LocationChecks', "locations": locations}]))
    return True


async def game_watcher(ctx: APosuContext):
    next_poll = 0.0
    while not ctx.exit_event.is_set():
        await asyncio.sleep(0.1)
        if time.monotonic() < next_poll or not ctx.auto_modes or not is_ready(ctx):
            continue
        success = True
        for mode in tracked_modes(ctx):
            try:
                success = await get_last_scores(ctx, mode, ctx.announce, quiet=True) and success
            except Exception:
                # a bug or an unexpected answer must not stop auto tracking for the whole session
                logger.exception("Auto Tracking failed, it will try again.")
                success = False
            await asyncio.sleep(1)
        next_poll = time.monotonic() + (POLL_INTERVAL if success else ERROR_RETRY_INTERVAL)


def main():
    async def _main(args):
        ctx = APosuContext(args.connect, args.password)
        ctx.load_credentials()
        ctx.load_settings()
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="server loop")
        if gui_enabled:
            ctx.run_gui()
        ctx.run_cli()
        progression_watcher = asyncio.create_task(
            game_watcher(ctx), name="osu!ProgressionWatcher")

        await ctx.exit_event.wait()
        ctx.server_address = None

        await progression_watcher

        await ctx.shutdown()

    import colorama

    Utils.init_logging("osu!Client", exception_logger="Client")
    parser = get_base_parser(description="osu! Client, for text interfacing.")

    args, rest = parser.parse_known_args()
    colorama.init()
    asyncio.run(_main(args))
    colorama.deinit()


if __name__ == '__main__':
    main()
