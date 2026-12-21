# **How to Set Up osu! AP**

### **1. Open Your Account Settings**

Go to your [osu! Account Settings](https://osu.ppy.sh/home/account/edit?utm_source=chatgpt.com).

If you don't have an osu! account yet, you will need to create one first.

### **2. Create an OAuth Application**

1. Scroll down to the **OAuth** section.
2. Click **New OAuth Application**. <img width="1034" height="450" alt="grafik" src="https://github.com/user-attachments/assets/b9f18098-d2f8-4724-b13d-321147aa364b" />
3. Enter an informative name, such as `(Name) osu!AP Client`.
4. In **Application Callback URLs**, enter:\
   `http://localhost:3914`
5. Click **Register Application**.
<img width="482" height="364" alt="grafik" src="https://github.com/user-attachments/assets/a5d5bb3d-93f3-4845-8693-b160bafb2f6d" />


### **3. Save Your OAuth Credentials**

You should now have a registered OAuth application.

Copy and save the following credentials for later:

- **Client ID**
- **Client Secret**



Important

**Do not share your Client Secret with anyone!**



If you accidentally expose it, don't panic. You can always reset it.

### **4. Find Your osu! User ID**

You will also need your osu! User ID.

You can find it in your profile URL.

**Example:**

`https://osu.ppy.sh/users/10794430`

Your User ID in this example is:

`10794430`

# Using the Client

### 1. Launch the Client
Launch the client through the **Archipelago Launcher**.

You will need to install the **apworld** before the client appears in the launcher.

### 2. Enter Your OAuth Credentials
When launching the client for the first time, you will need to enter your credentials:

- **Client ID**
- **Client Secret**
- **Player ID**

You can enter these using the following commands:

| Command | Description |
|---|---|
| `/set_client_id` | Set your OAuth Client ID |
| `/set_client_secret` | Set your OAuth Client Secret |
| `/set_player_id` | Set your osu! Player ID |

After entering all three credentials, use `/save_keys` to save them to a file.

Saved credentials and settings are loaded automatically at the next launch. The Client Secret is stored as plain
text in the `APosu` folder of your Archipelago user directory.

# The Songs and Settings tabs

With Archipelago 0.6.2 or newer, the client has two tabs, so no command is needed. They are shown in French on a French
system and in English otherwise (the commands stay in English).

On the first launch, **Settings** opens: create the OAuth application from there, paste the Client ID, the Client Secret
and your profile URL, then press *Save and test*. Auto tracking is turned on once the account is saved.

**Songs** starts with a form: server address, your name in this game and the room password if there is one. Once
connected it shows:

- how many Performance Points are left before the goal song, and how many songs you cleared;
- whether your clears are being sent, with a button to turn auto tracking on or off and *Check now*;
- your songs, with a search box. Songs unlocked since your last visit are marked **NEW**, with the name of the player
  who sent them;
- *Open* (or *Download* with the mirror) and *Difficulties* on every song.

# Commands for Play

### 1. Viewing and Downloading Songs

To see which songs you currently have in Logic, use:

`/songs`

You can download songs using `/download` followed by a Song Number.

`/songs` also shows the star ratings that count, and can be filtered: `/songs osu`, `taiko`, `catch`, `mania`,
`4k` or `7k`. `/check_diff 5` lists the difficulties of song 5.

By default songs open with osu!direct. On osu!stable this requires osu!supporter: use `/download_type mirror`
otherwise.

For example:
- `/download 5` – Downloads song number 5.
- `/download next` – Downloads the next available song in Logic.

**Important:** Use the number before the `:` in the song list, not the ID.

All songs will display their **Name** and **Beatmapset ID**, allowing you to make sure you have downloaded the correct version of each beatmap.

### 2. Automatic Score Tracking

After loading your credentials, use the following command to start tracking your scores:

`/Auto_Track [mode]`

The valid game modes are:

- `Osu`
- `Taiko`
- `Fruits`
- `Mania`

osu!AP checks for new passes every few seconds (only while you are connected to your slot), so please wait a moment
after completing a song before its items are sent. Plays made while the client was disconnected are picked up
afterwards, as long as they are still in your recent plays on osu!.

**Note:** Converted maps count towards the mode they are played in.

### 3. Additional Commands

There are several other useful commands:

| Command | Description |
|---|---|
| `/auto_download` | Automatically downloads the next song after a clear. |
| `/download_type` | Allows you to switch to osu!direct downloads. |
| `/save_settings` | Saves your current settings. |
| `/load_settings` | Loads your previously saved settings. |
| `/load_all` | Loads both your saved credentials and settings. |

Once you have saved both your credentials and settings, they are loaded automatically on future launches.

### 4. Sending Your Scores

If the score you set corresponds to a song you have already received or started with, it will send its items when you use:

`/update`

Alternatively, if Auto Tracking is enabled, your scores will be checked and sent automatically approximately every 4 seconds.

# Reaching Your Goal

After obtaining the required amount of **Performance Points (Music Sheets)**, your Goal Song will appear in `/songs`.

Download and clear your Goal Song, then submit your final scores to complete your game!

<img width="546" height="142" alt="grafik" src="https://github.com/user-attachments/assets/5c11ee28-fda3-4746-9692-8e037c68a18c" />

If anyone has any questions about Set-up, Oauth, The Client, or anything else about the APWorld, please feel free to ping kanave on the AP Discord!

# Example YAML

osu!standard only, 3 to 5 stars:

```yaml
name: YourName
game: "osu!"
"osu!":
  starting_songs: 5
  additional_songs: 30
  maximum_length: 300
  difficulty_sync: Strict_Any
  minimum_difficulty_standard: 300  # 3.00 stars
  maximum_difficulty_standard: 500  # 5.00 stars
  exclude_catch: true
  exclude_taiko: true
  exclude_4k: true
  exclude_7k: true
  exclude_other_keys: true
```
