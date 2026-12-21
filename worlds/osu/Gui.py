"""The "Songs" and "Settings" tabs of the osu! client. Everything here is also available as a command."""
# kvui has to be imported before anything from kivy
from kvui import GameManager

import time
import webbrowser

from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.metrics import dp
from kivy.properties import BooleanProperty, ListProperty, NumericProperty, StringProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.scrollview import MDScrollView

from Utils import async_start

from . import Client
from .Texts import Message, tr

OSU_SETTINGS_URL = "https://osu.ppy.sh/home/account/edit#oauth"
CALLBACK_URL = "http://localhost:3914"
CONNECT_TIMEOUT = 10

MODE_NAMES = {"osu": "osu!", "taiko": "taiko", "fruits": "catch", "mania": "mania"}
# mode of a beatmap in the song data -> name shown to the player
BEATMAP_MODE_NAMES = {"osu": "osu!", "taiko": "taiko", "fruits": "catch", "4k": "4K", "7k": "7K", "other": "mania"}

COLORS = {"info": (.86, .88, .95, 1), "success": (.45, .88, .55, 1), "warning": (1, .75, .35, 1),
          "error": (1, .48, .48, 1), "muted": (.66, .69, .79, 1)}

KV = """
<OsuButton>:
    size_hint: None, None
    height: dp(34)
    width: self.texture_size[0] + dp(26)
    pos_hint: {"center_y": .5}
    font_size: sp(14)
    filled: self.kind == "primary" or (self.kind == "chip" and self.selected)
    color: app.theme_cls.onPrimaryColor if self.filled else app.theme_cls.primaryColor
    disabled_color: self.color
    opacity: .35 if self.disabled else 1
    canvas.before:
        Color:
            rgba: app.theme_cls.primaryColor if self.filled else (app.theme_cls.surfaceContainerHighestColor if self.kind == "secondary" else (0, 0, 0, 0))
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(8)]
        Color:
            rgba: app.theme_cls.outlineColor if self.kind != "primary" and not self.filled else (0, 0, 0, 0)
        Line:
            rounded_rectangle: self.x + 1, self.y + 1, self.width - 2, self.height - 2, dp(8)

<OsuText>:
    theme_text_color: "Custom"
    text_color: self.tint
    text_size: self.width, None
    shorten: True
    shorten_from: "right"
    theme_font_size: "Custom"
    font_size: sp(14)

<OsuInput>:
    multiline: False
    write_tab: False
    size_hint_y: None
    height: dp(36)
    font_size: sp(15)
    padding: dp(10), (self.height - self.line_height) / 2
    background_normal: ""
    background_active: ""
    background_color: app.theme_cls.surfaceContainerHighestColor
    foreground_color: 1, 1, 1, 1
    cursor_color: app.theme_cls.primaryColor
    hint_text_color: .62, .65, .76, 1

<OsuRow>:
    size_hint_y: None
    height: dp(38)
    spacing: dp(8)

<OsuBadge>:
    size_hint: None, None
    height: dp(18)
    width: self.texture_size[0] + dp(10) if self.text else 0
    pos_hint: {"center_y": .5}
    font_size: sp(11)
    bold: True
    color: .08, .06, .02, 1
    canvas.before:
        Color:
            rgba: (1, .8, .3, 1) if self.text else (0, 0, 0, 0)
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(4)]

<OsuDot>:
    size_hint: None, None
    size: dp(12), dp(12)
    pos_hint: {"center_y": .5}
    canvas:
        Color:
            rgba: self.tint
        Ellipse:
            pos: self.pos
            size: self.size

<OsuSongRow>:
    padding: dp(12), dp(4), dp(24), dp(4)
    spacing: dp(8)
    canvas.before:
        Color:
            rgba: (.30, .20, .48, 1) if root.goal else app.theme_cls.surfaceContainerHighColor
        RoundedRectangle:
            pos: self.x, self.y + dp(2)
            size: self.width - dp(14), self.height - dp(4)
            radius: [dp(8)]
    MDBoxLayout:
        orientation: "vertical"
        padding: 0, dp(6)
        MDBoxLayout:
            spacing: dp(6) if root.badge else 0
            OsuBadge:
                text: root.badge
            OsuText:
                text: root.title_text
                bold: True
                font_size: sp(15)
                opacity: .55 if root.status == "locked" else 1
                pos_hint: {"center_y": .5}
        OsuText:
            text: root.details
            font_size: sp(12.5)
            tint: .74, .76, .85, 1
    OsuText:
        text: root.status_text
        size_hint_x: None
        width: dp(86) if root.status_text else 0
        halign: "center"
        tint: (.45, .88, .55, 1) if root.status == "done" else (.66, .69, .79, 1)
    OsuButton:
        kind: "secondary"
        text: root.info_text
        on_release: app.show_difficulty_popup(root.song_index)
    OsuButton:
        text: root.action_text
        width: dp(116)
        disabled: not root.can_open
        on_release: app.download(root.song_index)

<OsuSongList@MDRecycleView>:
    bar_width: dp(10)
    scroll_type: ["content", "bars"]
    RecycleBoxLayout:
        default_size: None, dp(62)
        default_size_hint: 1, None
        size_hint_y: None
        height: self.minimum_height
        orientation: "vertical"

<OsuConnectPanel>:
    anchor_x: "center"
    anchor_y: "center"
    MDBoxLayout:
        orientation: "vertical"
        size_hint: None, None
        width: min(dp(460), root.width - dp(20))
        height: self.minimum_height
        spacing: dp(10)
        OsuText:
            id: title
            size_hint_y: None
            height: dp(30)
            bold: True
            font_size: sp(20)
            halign: "center"
        OsuInput:
            id: address
            on_text_validate: root.submit()
        OsuInput:
            id: name
            on_text_validate: root.submit()
        OsuInput:
            id: password
            password: True
            on_text_validate: root.submit()
        OsuRow:
            height: dp(40)
            Widget:
            OsuButton:
                id: connect
                height: dp(40)
                width: dp(200)
                on_release: root.submit()
            Widget:
        OsuText:
            id: status
            size_hint_y: None
            height: dp(40)
            halign: "center"
            shorten: False

<OsuGamePanel>:
    orientation: "vertical"
    padding: dp(10), dp(6)
    spacing: dp(6)
    MDBoxLayout:
        size_hint_y: None
        height: dp(24)
        spacing: dp(10)
        OsuText:
            id: headline
            bold: True
            font_size: sp(16)
        OsuText:
            id: count
            size_hint_x: None
            width: dp(110)
            halign: "right"
            tint: .74, .76, .85, 1
    MDLinearProgressIndicator:
        id: progress
        size_hint_y: None
        height: dp(6)
    OsuRow:
        height: dp(46)
        padding: dp(12), dp(4), dp(8), dp(4)
        canvas.before:
            Color:
                rgba: app.theme_cls.surfaceContainerColor
            RoundedRectangle:
                pos: self.pos
                size: self.size
                radius: [dp(8)]
        OsuDot:
            id: dot
        OsuText:
            id: tracking
            shorten: False
            pos_hint: {"center_y": .5}
        OsuButton:
            id: check
            kind: "secondary"
            on_release: root.check_now()
        OsuButton:
            id: switch
            on_release: root.press_switch()
    MDBoxLayout:
        id: mode_row
        size_hint_y: None
        height: 0
        spacing: dp(6)
    OsuRow:
        id: filter_row
    FloatLayout:
        OsuSongList:
            id: song_list
            pos: self.parent.pos
            size: self.parent.size
        OsuText:
            id: empty
            pos: self.parent.pos
            size_hint: None, None
            size: self.parent.size
            text_size: self.width - dp(40), None
            shorten: False
            halign: "center"
            valign: "middle"
            tint: .74, .76, .85, 1
    OsuText:
        id: event
        size_hint_y: None
        height: dp(22)
        font_size: sp(13)

<OsuHeading@OsuText>:
    size_hint_y: None
    height: dp(28)
    bold: True
    font_size: sp(16)

<OsuFieldLabel@OsuText>:
    size_hint_x: None
    width: dp(190)
    shorten: False
    pos_hint: {"center_y": .5}

<OsuSettingsView>:
    bar_width: dp(8)
    scroll_type: ["content", "bars"]
    MDBoxLayout:
        orientation: "vertical"
        adaptive_height: True
        padding: dp(16), dp(10)
        spacing: dp(8)
        OsuRow:
            OsuHeading:
                id: step1
                pos_hint: {"center_y": .5}
            OsuButton:
                id: open_osu
                kind: "secondary"
                on_release: root.open_osu_settings()
        OsuRow:
            OsuText:
                id: callback
                pos_hint: {"center_y": .5}
            OsuButton:
                id: copy_url
                kind: "secondary"
                on_release: root.copy_callback()
        OsuHeading:
            id: step2
        OsuRow:
            OsuFieldLabel:
                id: client_id_label
            OsuInput:
                id: client_id
                pos_hint: {"center_y": .5}
        OsuRow:
            OsuFieldLabel:
                id: client_secret_label
            OsuInput:
                id: client_secret
                password: True
                pos_hint: {"center_y": .5}
        OsuText:
            id: secret_help
            size_hint_y: None
            height: dp(16)
            font_size: sp(12)
            tint: .66, .69, .79, 1
        OsuRow:
            OsuFieldLabel:
                id: player_id_label
            OsuInput:
                id: player_id
                pos_hint: {"center_y": .5}
                on_text_validate: root.save_account()
        OsuRow:
            height: dp(44)
            OsuButton:
                id: save
                on_release: root.save_account()
            OsuText:
                id: account_status
                shorten: False
                pos_hint: {"center_y": .5}
        OsuRow:
            id: next_row
        OsuHeading:
            id: maps_heading
        OsuRow:
            id: download_row
        OsuText:
            id: maps_help
            size_hint_y: None
            height: dp(36)
            shorten: False
            font_size: sp(12.5)
            tint: .74, .76, .85, 1
        OsuRow:
            id: auto_row
        OsuHeading:
            id: modes_heading
        OsuRow:
            id: modes_row
"""


class OsuButton(ButtonBehavior, Label):
    """kind: primary (filled), secondary (quiet) or chip (outlined, filled when selected)"""
    kind = StringProperty("primary")
    selected = BooleanProperty(False)
    filled = BooleanProperty(False)


class OsuText(MDLabel):
    tint = ListProperty(COLORS["info"])


class OsuInput(TextInput):
    pass


class OsuRow(MDBoxLayout):
    pass


class OsuBadge(Label):
    pass


class OsuDot(Widget):
    tint = ListProperty(COLORS["muted"])


class OsuSongRow(MDBoxLayout):
    song_index = NumericProperty(0)
    title_text = StringProperty("")
    details = StringProperty("")
    badge = StringProperty("")
    status = StringProperty("locked")
    status_text = StringProperty("")
    info_text = StringProperty("")
    action_text = StringProperty("")
    can_open = BooleanProperty(False)
    goal = BooleanProperty(False)


def chip(text: str, on_release) -> OsuButton:
    return OsuButton(kind="chip", text=text, on_release=lambda *_: on_release())


def stars_text(row: dict, synced: bool, show_mode: bool) -> str:
    parts = []
    for mode, ratings in row["ratings"].items():
        if len(ratings) == 1:
            stars = f"{ratings[0]:.2f}"
        elif synced and len(ratings) <= 3:
            stars = " / ".join(f"{rating:.2f}" for rating in ratings)
        else:
            stars = tr("{low} to {high}", low=f"{ratings[0]:.2f}", high=f"{ratings[-1]:.2f}")
        name = f"{BEATMAP_MODE_NAMES[mode]} " if show_mode else ""
        parts.append(name + tr("{stars} stars", stars=stars))
    return " | ".join(parts)


def origin_text(origin) -> str:
    if not origin:
        return ""
    kind, player = origin
    if kind == "start":
        return tr("starting song")
    if kind == "self":
        return tr("found by you")
    return tr("from {player}", player=player)


class OsuConnectPanel(AnchorLayout):
    def __init__(self, ctx, **kwargs):
        super().__init__(**kwargs)
        self.ctx = ctx
        self.attempt = 0.0
        self.ids.title.text = tr("Join the game")
        self.ids.address.hint_text = tr("Server address (e.g. archipelago.gg:12345)")
        self.ids.name.hint_text = tr("Your name in this game (slot)")
        self.ids.password.hint_text = tr("Room password (only if there is one)")
        self.ids.connect.text = tr("Connect")
        self.ids.address.text = ctx.suggested_address or "archipelago.gg:"
        self.ids.name.text = ctx.slot_name

    def submit(self, address: str = "") -> None:
        address = (address or self.ids.address.text).strip()
        name = self.ids.name.text.strip()
        if not address or not name:
            self.show_status(tr("Fill in the server address and your name."), "warning")
            return
        self.ids.address.text = address
        self.attempt = time.monotonic()
        self.show_status(tr("Connecting..."), "info")
        Client.connect_to(self.ctx, address, name, self.ids.password.text)

    def show_status(self, text: str, level: str) -> None:
        self.ids.status.text = text
        self.ids.status.tint = COLORS[level]

    def refresh(self) -> None:
        if self.ctx.refusal:
            self.attempt = 0.0
            self.show_status(self.ctx.refusal, "error")
        elif self.attempt and time.monotonic() - self.attempt > CONNECT_TIMEOUT:
            self.attempt = 0.0
            self.show_status(tr("Could not connect. Check the address, the port and your name."), "error")


class OsuGamePanel(MDBoxLayout):
    def __init__(self, ctx, open_settings, **kwargs):
        super().__init__(**kwargs)
        self.ctx = ctx
        self.open_settings = open_settings
        self.view = "play"
        self.mode = ""
        self.shown = None
        self.notified = set()
        self.notified_key = ""
        self.ids.song_list.viewclass = OsuSongRow

        self.views = {view: chip("", lambda v=view: self.set_view(v)) for view in ("play", "done", "all")}
        for button in self.views.values():
            self.ids.filter_row.add_widget(button)
        self.search = OsuInput(hint_text=tr("Search a title or artist"), pos_hint={"center_y": .5})
        self.search.bind(text=lambda *_: self.show_list_from_top())
        self.ids.filter_row.add_widget(self.search)
        self.modes = {}
        self.ids.check.text = tr("Check now")

    def show_list_from_top(self) -> None:
        self.refresh()
        self.ids.song_list.scroll_y = 1

    def set_view(self, view: str) -> None:
        self.view = view
        self.show_list_from_top()

    def set_mode(self, mode: str) -> None:
        self.mode = "" if self.mode == mode else mode
        self.show_list_from_top()

    def press_switch(self) -> None:
        if not self.ctx.has_credentials():
            self.open_settings()
            return
        self.ctx.auto_modes = [] if self.ctx.auto_modes else [Client.RUN_MODES]
        self.ctx.last_api_error = ""
        self.ctx.save_settings()
        self.refresh()

    def check_now(self) -> None:
        async def check():
            for mode in Client.tracked_modes(self.ctx) or Client.run_modes(self.ctx):
                await Client.get_last_scores(self.ctx, mode, self.ctx.announce)
        async_start(check())

    def refresh_tracking(self) -> None:
        ctx = self.ctx
        check, switch = self.ids.check, self.ids.switch
        if not ctx.has_credentials():
            level, text = "warning", tr("Set up your osu! account to send your clears.")
            switch.text, switch.kind = tr("Set up"), "primary"
        elif not ctx.auto_modes:
            level, text = "warning", tr("Auto tracking is off: your clears are not sent.")
            switch.text, switch.kind = tr("Turn on"), "primary"
        else:
            level, text = (("error", ctx.last_api_error) if ctx.last_api_error
                           else ("success", tr("Auto tracking is on: just pass a song.")))
            switch.text, switch.kind = tr("Turn off"), "secondary"
        self.ids.dot.tint = COLORS[level]
        self.ids.tracking.text = text
        # nothing to check without an account
        check.disabled = not ctx.has_credentials()

    def update_mode_buttons(self, rows: list) -> None:
        """A filter per mode, only when the run mixes several of them"""
        found = set().union(*(row["ratings"] for row in rows))
        present = [mode for mode in MODE_NAMES if found & Client.SONG_FILTERS[mode]]
        if len(present) < 2:
            present = []
        if list(self.modes) != present:
            self.ids.mode_row.clear_widgets()
            self.modes = {mode: chip(MODE_NAMES[mode], lambda m=mode: self.set_mode(m)) for mode in present}
            for button in self.modes.values():
                self.ids.mode_row.add_widget(button)
            self.ids.mode_row.height = dp(36) if present else 0
        if self.mode not in self.modes:
            self.mode = ""
        for mode, button in self.modes.items():
            button.selected = mode == self.mode

    def notify_new_songs(self, rows: list) -> None:
        """Says when another player sent a song, their checks are not visible from here otherwise"""
        if self.notified_key != self.ctx.known_key:
            self.notified_key = self.ctx.known_key
            self.notified = set()
        fresh = [row for row in rows
                 if row["new"] and row["id"] not in self.notified and row["origin"][0] == "player"]
        if not fresh:
            return
        self.notified.update(row["id"] for row in fresh)
        if len(fresh) == 1:
            title = f"{fresh[0]['artist']} - {fresh[0]['title']}"
            text = tr("New song from {player}: {title}", player=fresh[0]["origin"][1], title=title)
        else:
            text = tr("{count} new songs unlocked", count=len(fresh))
        self.ctx.announce(Message(text, "success"))

    def refresh(self) -> None:
        ctx = self.ctx
        Client.update_known_items(ctx)
        everything = Client.song_rows(ctx, "all")
        self.notify_new_songs(everything)
        self.refresh_tracking()
        self.update_mode_buttons(everything)

        songs = [row for row in everything if not row["goal"]]
        cleared = sum(row["status"] == "done" for row in songs)
        have = Client.count_item(ctx, Client.PERFORMANCE_POINTS_ID)
        needed = ctx.preformance_points_needed
        goal = next((row["status"] for row in everything if row["goal"]), "locked")
        if goal == "done":
            headline = tr("Goal complete, well played!")
        elif goal == "play":
            headline = tr("Goal song unlocked: go for it!")
        elif needed - have == 1:
            headline = tr("One more Performance Point to unlock the goal song")
        else:
            headline = tr("{count} more Performance Points to unlock the goal song", count=needed - have)
        self.ids.headline.text = headline
        self.ids.count.text = tr("{cleared}/{total} cleared", cleared=cleared, total=len(songs))
        self.ids.progress.value = min(100, 100 * have / max(1, needed))

        for view, label in (("play", "To play ({count})"), ("done", "Cleared ({count})"), ("all", "All ({count})")):
            count = len(everything) if view == "all" else sum(row["status"] == view for row in everything)
            self.views[view].text = tr(label, count=count)
            self.views[view].selected = view == self.view

        query = self.search.text.strip().lower()
        rows = [row for row in everything
                if (self.view == "all" or row["status"] == self.view)
                and (not self.mode or set(row["ratings"]) & Client.SONG_FILTERS[self.mode])
                and query in f"{row['artist']} {row['title']}".lower()]
        if self.view == "play":
            # the goal first, then what just arrived, newest on top
            rows.sort(key=lambda row: (not row["goal"], not row["new"], -row["position"] if row["new"] else 0))
        data = [self.row_data(row) for row in rows]
        # only rebuild the list when it changed, so scrolling is not disturbed
        if data != self.shown:
            self.shown = data
            self.ids.song_list.data = data
        if data:
            self.ids.empty.text = ""
        elif query or self.mode or self.view == "all":
            self.ids.empty.text = tr("No song matches.")
        elif self.view == "done":
            self.ids.empty.text = tr("No song cleared yet.")
        else:
            self.ids.empty.text = tr("Nothing to play right now. Your friends' checks can unlock more songs.")

        self.ids.event.text = ctx.last_event
        self.ids.event.tint = COLORS[getattr(ctx.last_event, "level", "info")]

    def row_data(self, row: dict) -> dict:
        busy = row["id"] in self.ctx.downloading
        if busy:
            action = tr("Downloading...")
        else:
            action = tr("Open") if self.ctx.download_type == "direct" else tr("Download")
        details = [stars_text(row, bool(self.ctx.difficulty_sync), bool(self.modes)), origin_text(row["origin"])]
        return {"song_index": row["index"], "goal": row["goal"], "status": row["status"],
                "title_text": f"{row['artist']} - {row['title']}",
                "details": "   ·   ".join(part for part in details if part),
                "badge": tr("Goal") if row["goal"] else tr("NEW") if row["new"] else "",
                "status_text": {"done": tr("Cleared"), "locked": tr("Locked")}.get(row["status"], ""),
                "info_text": tr("Difficulties"), "action_text": action,
                "can_open": row["status"] != "locked" and not busy}


class OsuSongsView(MDBoxLayout):
    """The connection form until the player has joined, the song list afterwards"""

    def __init__(self, ctx, open_settings, **kwargs):
        super().__init__(**kwargs)
        self.ctx = ctx
        self.connect_panel = OsuConnectPanel(ctx)
        self.game_panel = OsuGamePanel(ctx, open_settings)
        self.add_widget(self.connect_panel)

    def refresh(self) -> None:
        wanted = self.game_panel if self.ctx.pairs else self.connect_panel
        if wanted.parent is None:
            self.clear_widgets()
            self.add_widget(wanted)
            if wanted is self.game_panel:
                self.connect_panel.attempt = 0.0
                self.connect_panel.show_status("", "info")
        wanted.refresh()


class OsuSettingsView(MDScrollView):
    def __init__(self, ctx, open_songs, **kwargs):
        super().__init__(**kwargs)
        self.ctx = ctx
        self.filled = None
        ids = self.ids
        ids.step1.text = tr("1. Create an OAuth application on osu!")
        ids.open_osu.text = tr("Open osu! settings")
        ids.callback.text = tr("Callback URL to enter: {url}", url=CALLBACK_URL)
        ids.copy_url.text = tr("Copy")
        ids.step2.text = tr("2. Paste its two keys and your profile address")
        ids.client_id_label.text = tr("Client ID")
        ids.client_secret_label.text = tr("Client Secret")
        ids.player_id_label.text = tr("Profile URL or player ID")
        ids.save.text = tr("Save and test")
        ids.maps_heading.text = tr("Opening the maps")
        ids.maps_help.text = tr("osu!direct needs osu!supporter on osu!stable. "
                                "The mirror (beatconnect.io) works without it.")

        self.see_songs = OsuButton(text=tr("See my songs"), on_release=lambda *_: open_songs())
        self.download_types = {}
        for download_type, label in (("direct", "osu!direct"), ("mirror", "Mirror")):
            self.download_types[download_type] = chip(tr(label), lambda t=download_type: self.set_download_type(t))
            ids.download_row.add_widget(self.download_types[download_type])
        self.auto_download = chip(tr("Open the next song after a clear"), self.toggle_auto_download)
        ids.auto_row.add_widget(self.auto_download)
        self.modes = {}
        for mode, label in MODE_NAMES.items():
            self.modes[mode] = chip(label, lambda m=mode: self.toggle_mode(m))
            ids.modes_row.add_widget(self.modes[mode])

    def open_osu_settings(self) -> None:
        webbrowser.open(OSU_SETTINGS_URL)

    def copy_callback(self) -> None:
        Clipboard.copy(CALLBACK_URL)
        self.ids.copy_url.text = tr("Copied")

    def set_download_type(self, download_type: str) -> None:
        self.ctx.download_type = download_type
        self.ctx.save_settings()
        self.refresh()

    def toggle_auto_download(self) -> None:
        self.ctx.auto_download = not self.ctx.auto_download
        self.ctx.save_settings()
        self.refresh()

    def toggle_mode(self, mode: str) -> None:
        modes = Client.tracked_modes(self.ctx)
        if mode in modes:
            modes.remove(mode)
        else:
            modes.append(mode)
        self.ctx.auto_modes = modes
        self.ctx.save_settings()
        self.refresh()

    def show_account_status(self, text: str, level: str) -> None:
        self.ids.account_status.text = text
        self.ids.account_status.tint = COLORS[level]

    def save_account(self) -> None:
        client_id = self.ids.client_id.text.strip()
        secret = self.ids.client_secret.text.strip() or self.ctx.client_secret
        player_id = Client.parse_player_id(self.ids.player_id.text)
        if not client_id.isdigit():
            self.show_account_status(tr("The Client ID is a number."), "warning")
        elif not secret:
            self.show_account_status(tr("Paste your Client Secret."), "warning")
        elif not player_id:
            self.show_account_status(tr("Give your profile URL or the number at the end of it."), "warning")
        else:
            self.ctx.client_id, self.ctx.client_secret, self.ctx.player_id = client_id, secret, player_id
            self.ctx.token = ''
            self.ctx.last_api_error = ''
            self.ctx.save_credentials()
            # sending clears is what the account is for
            if not self.ctx.auto_modes:
                self.ctx.auto_modes = [Client.RUN_MODES]
                self.ctx.save_settings()
            # the secret is not kept on screen
            self.ids.client_secret.text = ""
            self.filled = None
            self.show_account_status(tr("Saved. Contacting osu!..."), "info")
            async_start(self.test_account())

    async def test_account(self) -> None:
        try:
            user = await Client.api_get(self.ctx, f"users/{self.ctx.player_id}/osu")
        except Client.OsuApiError as error:
            self.show_account_status(tr("Saved, but: {error}", error=error), "error")
            return
        text = "All good, {player}! Auto tracking is on." if self.ctx.auto_modes else "All good, {player}!"
        self.show_account_status(tr(text, player=user['username']), "success")
        if self.see_songs.parent is None:
            self.ids.next_row.add_widget(self.see_songs)

    def refresh(self) -> None:
        ctx = self.ctx
        # fill the fields when the account changes, not while the player is typing
        account = (ctx.client_id, ctx.player_id, bool(ctx.client_secret))
        if account != self.filled:
            self.filled = account
            self.ids.client_id.text = ctx.client_id
            self.ids.player_id.text = ctx.player_id
            self.ids.secret_help.text = (tr("A secret is saved. Leave empty to keep it.") if ctx.client_secret
                                         else tr("Stored as plain text on this computer."))
        self.ids.next_row.height = dp(38) if self.see_songs.parent else 0
        for download_type, button in self.download_types.items():
            button.selected = download_type == ctx.download_type
        self.auto_download.selected = ctx.auto_download
        # the modes of the run are only known once connected
        self.ids.modes_heading.text = tr("Tracked modes") if ctx.pairs else ""
        self.ids.modes_row.opacity = 1 if ctx.pairs else 0
        tracked = Client.tracked_modes(ctx)
        for mode, button in self.modes.items():
            button.selected = mode in tracked
            button.disabled = not ctx.pairs


class OsuManager(GameManager):
    logging_pairs = [("Client", "Archipelago")]
    base_title = "Archipelago osu! Client"

    def build(self):
        Builder.load_string(KV)
        container = super().build()
        self.songs_view = OsuSongsView(self.ctx, lambda: self.show_tab(self.settings_tab))
        self.songs_tab = self.add_client_tab(tr("Songs"), self.songs_view)
        self.settings_view = OsuSettingsView(self.ctx, lambda: self.show_tab(self.songs_tab))
        self.settings_tab = self.add_client_tab(tr("Settings"), self.settings_view)
        self.was_connected = False
        self.difficulty_popup = None
        self.songs_view.connect_panel.ids.address.bind(
            text=lambda _, text: setattr(self.server_connect_bar, "text", text))
        self.refresh_osu()
        Clock.schedule_interval(self.refresh_osu, 0.5)
        # start on what the player has to do next, not on the list of commands
        Clock.schedule_once(lambda _: self.show_tab(self.songs_tab if self.ctx.has_credentials()
                                                    else self.settings_tab), 0.2)
        return container

    def show_tab(self, tab) -> None:
        tab.dispatch("on_release")

    def refresh_osu(self, *_) -> None:
        self.songs_view.refresh()
        self.settings_view.refresh()
        connected = bool(self.ctx.pairs)
        # once per connection: the songs, or the settings if the account is missing
        if connected and not self.was_connected:
            self.show_tab(self.songs_tab if self.ctx.has_credentials() else self.settings_tab)
        self.was_connected = connected

    def connect_button_action(self, button):
        """The Connect button at the top uses the name from the form, instead of asking in the command box"""
        if self.ctx.server:
            super().connect_button_action(button)
            return
        self.show_tab(self.songs_tab)
        self.songs_view.connect_panel.submit(self.server_connect_bar.text.replace("/connect ", ""))

    def download(self, song_index: int) -> None:
        song = list(self.ctx.pairs)[song_index]
        async_start(Client.download_song(self.ctx, self.ctx.pairs[song], self.ctx.announce))

    def show_difficulty_popup(self, song_index: int) -> None:
        song = list(self.ctx.pairs)[song_index]
        beatmapset = self.ctx.pairs[song]
        content = MDBoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        box = MDBoxLayout(orientation="vertical", adaptive_height=True, spacing=dp(6))
        beatmaps = sorted(Client.counted_beatmaps(self.ctx, beatmapset), key=lambda b: (b["mode"], b["sr"]))
        mixed = len({beatmap["mode"] for beatmap in beatmaps}) > 1 or bool(self.songs_view.game_panel.modes)
        popup = Popup(title=f"{beatmapset['artist']} - {beatmapset['title']}", content=content,
                      size_hint=(.85, None), height=min(dp(170) + dp(44) * len(beatmaps), Window.height * .85), background="",
                      background_color=self.theme_cls.surfaceContainerColor,
                      separator_color=self.theme_cls.primaryColor, title_size="16sp")

        def play(beatmap_id: int) -> None:
            self.ctx.opened_songs.add(beatmapset["id"])
            webbrowser.open(f"osu://b/{beatmap_id}")

        labels = {}
        for beatmap in beatmaps:
            text = tr("{stars} stars", stars=format(beatmap["sr"], ".2f"))
            if mixed:
                text += f"   ({BEATMAP_MODE_NAMES[beatmap['mode']]})"
            row = OsuRow()
            label = OsuText(text=text, pos_hint={"center_y": .5})
            labels[beatmap["id"]] = (label, text)
            row.add_widget(label)
            # osu!direct can open one difficulty, the mirror only downloads the whole set
            if self.ctx.download_type == "direct":
                row.add_widget(OsuButton(text=tr("Play"), on_release=lambda _, i=beatmap["id"]: play(i)))
            row.add_widget(OsuButton(
                kind="secondary", text=tr("Web page"),
                on_release=lambda _, i=beatmap["id"]: webbrowser.open(f"https://osu.ppy.sh/b/{i}")))
            box.add_widget(row)
        scroll = MDScrollView()
        scroll.add_widget(box)
        content.add_widget(scroll)
        content.add_widget(OsuText(
            text=tr("Only these difficulties send the check." if self.ctx.difficulty_sync
                    else "Any difficulty of this song sends the check."),
            size_hint_y=None, height=dp(22), shorten=False, tint=COLORS["muted"]))
        bottom = OsuRow()
        bottom.add_widget(Widget())
        bottom.add_widget(OsuButton(kind="secondary", text=tr("Close"), on_release=lambda *_: popup.dismiss()))
        content.add_widget(bottom)
        popup.open()
        self.difficulty_popup = popup

        async def add_names():
            # names are not part of the seed, ask osu! when an account is set up
            if not self.ctx.has_credentials():
                return
            try:
                data = await Client.api_get(self.ctx, f"beatmapsets/{beatmapset['id']}")
            except Client.OsuApiError:
                return
            for beatmap in data["beatmaps"]:
                if beatmap["id"] in labels:
                    label, text = labels[beatmap["id"]]
                    label.text = f"{beatmap['version']}   ·   {text}"
        async_start(add_names())
