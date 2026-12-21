"""French versions of what the player reads. Every other system language gets English."""
import os
import sys


def detect_language() -> str:
    if sys.platform == "win32":
        try:
            import ctypes
            # primary language id of the Windows display language, 0x0C is French
            return "fr" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x0C else "en"
        except (AttributeError, OSError):
            pass
    value = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or ""
    return "fr" if value.lower().startswith("fr") else "en"


LANGUAGE = detect_language()


class Message(str):
    """A text with a level, which gives it a color under the song list"""
    level = "info"

    def __new__(cls, text: str, level: str = "info"):
        message = super().__new__(cls, text)
        message.level = level
        return message


FR = {
    # messages about plays
    "{title}: you don't have enough Performance Points yet.":
        "{title} : il te manque des Performance Points.",
    "{title}: you don't have this song ({song}) unlocked.":
        "{title} : ce morceau ({song}) n'est pas encore débloqué.",
    "{title}: your settings do not allow difficulty reduction mods.":
        "{title} : les mods qui facilitent sont interdits dans cette partie.",
    "{title}: grade too low, you need at least {grade}.":
        "{title} : grade trop bas, il faut au moins {grade}.",
    "{title}: wrong difficulty. The ones that count: {difficulties}":
        "{title} : mauvaise difficulté. Celles qui comptent : {difficulties}",
    "{title}: your settings do not allow converts.":
        "{title} : les maps converties sont interdites dans cette partie.",
    "{title}: goal complete!": "{title} : objectif atteint, bravo !",
    "{title}: {song} cleared!": "{title} : {song} réussi !",
    "Set a Player ID": "Renseigne ton Player ID",
    "Connect to your slot first. Your plays are kept by osu! until then.":
        "Connecte-toi d'abord à la partie. osu! garde tes scores en attendant.",
    "Connection to osu! restored.": "Connexion à osu! rétablie.",
    "No new plays found.": "Aucun nouveau score.",
    "No plays found. Check the game mode.": "Aucun score trouvé. Vérifie le mode de jeu.",
    "None of your new plays are on a song of this run.":
        "Aucun de tes nouveaux scores ne correspond à un morceau de la partie.",
    # osu! servers
    "Could not reach the osu! servers ({error}).": "Serveurs osu! injoignables ({error}).",
    "Please set your Client ID and Client Secret.": "Renseigne ton Client ID et ton Client Secret.",
    "osu! refused to log in (HTTP {status}). Check your Client ID and Client Secret.":
        "osu! a refusé la connexion (HTTP {status}). Vérifie ton Client ID et ton Client Secret.",
    "osu! did not find this. Check your Player ID.": "osu! ne trouve pas. Vérifie ton Player ID.",
    "Too many requests to osu!, waiting before trying again.":
        "Trop de requêtes vers osu!, nouvel essai dans un moment.",
    "The osu! API answered with an error (HTTP {status}).": "L'API osu! répond par une erreur (HTTP {status}).",
    # downloads
    "Please download {label} from {page}": "Télécharge {label} depuis {page}",
    "Opening in osu!direct (nothing happens? use the mirror): {label}":
        "Ouverture dans osu!direct (rien ? passe sur le miroir) : {label}",
    "Already downloading {label}": "Téléchargement déjà en cours : {label}",
    "Downloading {label}": "Téléchargement : {label}",
    "Download failed (HTTP {status}). Get the map from {page}":
        "Échec du téléchargement (HTTP {status}). Prends la map sur {page}",
    "Downloaded: {amount}": "Téléchargé : {amount}",
    "The mirror did not send a beatmap. Get the map from {page}":
        "Le miroir n'a pas envoyé de map. Prends-la sur {page}",
    "Opening {filename}...": "Ouverture de {filename}...",
    "An error occurred: {error}. Get the map from {page}": "Erreur : {error}. Prends la map sur {page}",
    # connection status
    "Keys loaded. Auto tracking is on.": "Identifiants chargés. Le suivi automatique est actif.",
    "Keys loaded. Auto tracking is off.": "Identifiants chargés. Le suivi automatique est désactivé.",
    "Set up your osu! account in the Settings tab (or with /set_client_id).":
        "Configure ton compte osu! dans l'onglet Réglages (ou avec /set_client_id).",
    # tabs
    "Songs": "Morceaux",
    "Settings": "Réglages",
    "Join the game": "Rejoindre la partie",
    "Server address (e.g. archipelago.gg:12345)": "Adresse du serveur (ex. archipelago.gg:12345)",
    "Your name in this game (slot)": "Ton pseudo dans la partie (slot)",
    "Room password (only if there is one)": "Mot de passe (seulement s'il y en a un)",
    "Connect": "Se connecter",
    "Fill in the server address and your name.": "Remplis l'adresse du serveur et ton pseudo.",
    "Connecting...": "Connexion...",
    "Nobody is called {name} in this game. Check the name (capitals count).":
        "Personne ne s'appelle {name} dans cette partie. Vérifie le pseudo (les majuscules comptent).",
    "{name} is not an osu! player in this game.": "{name} n'est pas un joueur osu! dans cette partie.",
    "Wrong room password.": "Mot de passe de la salle incorrect.",
    "This room needs a password.": "Cette salle demande un mot de passe.",
    "Could not connect. Check the address and the port.": "Connexion impossible. Vérifie l'adresse et le port.",
    "Could not connect. Check the address, the port and your name.":
        "Connexion impossible. Vérifie l'adresse, le port et ton pseudo.",
    "{count} more Performance Points to unlock the goal song":
        "Encore {count} Performance Points pour débloquer le morceau final",
    "One more Performance Point to unlock the goal song":
        "Encore 1 Performance Point pour débloquer le morceau final",
    "Goal song unlocked: go for it!": "Morceau final débloqué : à toi de jouer !",
    "Goal complete, well played!": "Objectif atteint, bien joué !",
    "{cleared}/{total} cleared": "{cleared}/{total} réussis",
    "Set up your osu! account to send your clears.": "Configure ton compte osu! pour envoyer tes réussites.",
    "Set up": "Configurer",
    "Auto tracking is off: your clears are not sent.": "Suivi désactivé : tes réussites ne sont pas envoyées.",
    "Turn on": "Activer",
    "Turn off": "Désactiver",
    "Auto tracking is on: just pass a song.": "Suivi actif : réussis un morceau, il part tout seul.",
    "Check now": "Vérifier",
    "To play ({count})": "À jouer ({count})",
    "Cleared ({count})": "Réussis ({count})",
    "All ({count})": "Tous ({count})",
    "Search a title or artist": "Chercher un titre ou un artiste",
    "NEW": "NOUVEAU",
    "Goal": "FINAL",
    "Cleared": "Réussi",
    "Locked": "Verrouillé",
    "from {player}": "envoyé par {player}",
    "found by you": "trouvé par toi",
    "starting song": "morceau de départ",
    "{stars} stars": "{stars} étoiles",
    "{low} to {high}": "{low} à {high}",
    "Difficulties": "Difficultés",
    "Open": "Ouvrir",
    "Download": "Télécharger",
    "Downloading...": "En cours...",
    "Nothing to play right now. Your friends' checks can unlock more songs.":
        "Rien à jouer pour l'instant. Les checks de tes amis peuvent débloquer d'autres morceaux.",
    "No song cleared yet.": "Aucun morceau réussi pour l'instant.",
    "No song matches.": "Aucun morceau ne correspond.",
    "New song from {player}: {title}": "Nouveau morceau de {player} : {title}",
    "New song unlocked: {title}": "Nouveau morceau débloqué : {title}",
    "{count} new songs unlocked": "{count} nouveaux morceaux débloqués",
    "Close": "Fermer",
    "Play": "Jouer",
    "Web page": "Page web",
    "Only these difficulties send the check.": "Seules ces difficultés envoient le check.",
    "Any difficulty of this song sends the check.": "N'importe quelle difficulté de ce morceau envoie le check.",
    "1. Create an OAuth application on osu!": "1. Crée une application OAuth sur osu!",
    "Open osu! settings": "Ouvrir les réglages osu!",
    "Callback URL to enter: {url}": "URL de retour à indiquer : {url}",
    "Copy": "Copier",
    "Copied": "Copié",
    "2. Paste its two keys and your profile address": "2. Colle ses deux clés et l'adresse de ton profil",
    "Client ID": "Client ID",
    "Client Secret": "Client Secret",
    "Profile URL or player ID": "Lien de ton profil ou ID",
    "A secret is saved. Leave empty to keep it.": "Un secret est enregistré. Laisse vide pour le garder.",
    "Stored as plain text on this computer.": "Enregistré en clair sur cet ordinateur.",
    "Save and test": "Enregistrer et tester",
    "The Client ID is a number.": "Le Client ID est un nombre.",
    "Paste your Client Secret.": "Colle ton Client Secret.",
    "Give your profile URL or the number at the end of it.":
        "Donne l'adresse de ton profil ou le nombre à la fin.",
    "Saved. Contacting osu!...": "Enregistré. Contact avec osu!...",
    "All good, {player}! Auto tracking is on.": "C'est bon, {player} ! Le suivi automatique est actif.",
    "All good, {player}!": "C'est bon, {player} !",
    "Saved, but: {error}": "Enregistré, mais : {error}",
    "See my songs": "Voir mes morceaux",
    "Opening the maps": "Ouverture des maps",
    "osu!direct": "osu!direct",
    "Mirror": "Miroir",
    "osu!direct needs osu!supporter on osu!stable. The mirror (beatconnect.io) works without it.":
        "Sur osu!stable, osu!direct demande le supporter. Le miroir (beatconnect.io) marche sans.",
    "Open the next song after a clear": "Ouvrir le suivant après une réussite",
    "On": "Oui",
    "Off": "Non",
    "Tracked modes": "Modes suivis",
}


def tr(text: str, **values) -> str:
    if LANGUAGE == "fr":
        text = FR.get(text, text)
    return text.format(**values) if values else text
