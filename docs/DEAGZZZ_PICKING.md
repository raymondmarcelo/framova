# deagzzzshorts style: how Claude should pick clips (draft)

Source: the 38 transcripts in `Documents/deagzzzshorts Transcripts` (YouTube auto-captions, text only).
Nothing here is wired into the app yet. It becomes `PICK` + `recipe.md` of a new `sclip/styles/deagzzz/` style.

## What the channel posts

All 38 are **iShowSpeed IRL** moments (only 2 are gaming: Fortnite emote, Marvel Rivals names).
Length: **10-58 s**, most around **35-45 s**. Two shapes:
- **Quick hit, 10-25 s** (12 of 38): one thing happens + one reaction. Whistle, pitbull bark, cake ball, "pepe".
- **Full exchange, 35-58 s** (26 of 38): one premise played out, something new every 3-5 s.

The five kinds of moment, by how often they show up:

| Kind | Count | Examples | Shape |
|---|---|---|---|
| Conversation goes sideways | 12 | Green Apple kid, cartoons kid, "listen" guy, 2-step verification (bark), Steve Bonanno NPC, PS5 or Xbox, "Negro" surname, fake Ronaldo teammate | He asks a stranger / kid / fan a simple question -> wrong or weird answer -> he pushes, the same line repeats and escalates -> the other person lands the last line |
| Wholesome | 8 | iPhone for the blind kid, Fortnite emote, Ronaldo retires, awards, fan hug, Ronaldo watch | The reason it matters is said in the clip -> the gift / reveal -> the emotion. Ends on music |
| Challenge with a number | 6 | 100m 10.35, 40-yard 3.88, race vs Sha'Carri, race vs 40-year-old, bench 225, juggle for $1M | Stakes said in the first 10 s (time to beat, money, KFC) -> attempt -> result + reaction. Retries are kept when the second one pays off |
| Speed loses it | 6 | Danish guard, Biggie Smalls kick, car thief, dog trick, takes the car | A bit or a prank turns: he snaps, protects someone, or gets clapped back |
| Quick visual / skill | 6 | headshot, "good at every sport", Marvel names, bull edit | Mostly picture + one line from him |

What they share:
1. **First line = the start of the interaction.** "Yo bro, you got PS5 or Xbox?", "Who are you?", "What's your favourite cartoon?", "Speed, if you can juggle this 10 times...". No walking, no reading chat, no "okay chat so".
2. **The premise is clear by second 5**, usually from the question itself.
3. **The payoff is often the OTHER person's line** ("Dude, I want to call the police on you." / "Why are you screaming at me Steve?"). Speed is the one asking or the straight man as often as he is the joke.
4. **Repetition that escalates** is the signature of the long ones: "listen" x12, "green apple" x4, cheating and losing twice, "bark".
5. **Ends right on the punchline**, often mid-reply ("For what?"), then outro music. Never the walk away.

## The prompt (what Claude would be told)

This replaces the generic "8. Any style: ..." line in `pick.FIND_RULES` for this style:

```
8. deagzzz style - iShowSpeed IRL. Pick ONE interaction with ONE premise a stranger gets in 5 s, played fast:
   something new every 3-5 s. Start on the first line of the interaction (a question, a dare, a bet, a stranger
   walking up) - never walking, chat reading or "okay chat". End ON the punchline or the biggest reaction, even
   mid-reply; the other person's line is often the payoff. Best kinds, in order:
   a) a conversation that goes sideways: a kid / stranger / fan gives a wrong or weird answer, won't believe it is
      him, or won't stop; he pushes, the same line repeats and gets bigger, until a last line lands;
   b) wholesome: a gift, a fan, an award, his hero - WHY it matters must be said in the clip, end on the emotion;
   c) a challenge with a number: stakes up front (time, money, a bet), the attempt, the result and his reaction
      (keep a retry only if it pays off);
   d) he loses it: a bit or prank where he snaps, protects someone or gets clapped back;
   e) quick hit (10-25 s): one thing happens on screen + his one line.
   Length: quick hit 10-25 s, an exchange 35-58 s. Skip menus, long walks, sponsor reads, talking to chat about
   nothing, and anything where the funny part is only on screen and we can't tell from the words.
```

Picking-rule changes the base prompt needs for this style (it is written for gaming streams):
- Rule 5 "Only clips about the game or the streamer's reaction to it" -> off for IRL.
- Rule 7b "Judge the moment by what the STREAMER says" -> other people's lines count here, they're often the payoff.
  TTS / donations / ads still don't count.

## Titles

- 25-50 characters, usually starts with **"Bro ..."** (15 of 38) or **"Speed ..."**.
- 1-2 words in CAPS for emphasis: EVERY, NOT, CRAZY, DIRTY, UNEXPECTED, SCARED AF.
- Slang: fr, lowk, "ahh question", "caught in 4K 60fps", "NPC", "W SPEED".
- Hints at the moment instead of giving away the punchline ("The ending was so UNEXPECTED fr").
- **Two emojis at the end**, picked by mood:

| Mood | Emojis |
|---|---|
| chaos, confrontation, cringe | 💀💀 |
| awkward / funny, "bro please" | 😭🙏 |
| wholesome | 😭❤️‍🩹 😂❤️‍🩹 😭💖 |
| impressive | 💀🔥 🔥🔥 👑🔥 |
| ironic / sad | 🥀🥀 😔💔 |
| laughing | 😂😂 🤣🤣 |

(Emojis go in the upload title only. Stickers on the video stay off, as the app already does.)

## Reference clips to put in refs.json for this style

Sending all 38 would be ~23k characters per transcript part, too much. One or two per kind is enough:
- 32 Green Apple kid (conversation, repetition)
- 06 "Speed should listen to this guy" (repetition)
- 36 2-Step Verification (won't believe it's him)
- 21 Cheating and still losing TWICE (challenge, retry)
- 03 100m in 10.35 (challenge with a number)
- 26 W SPEED iPhone gift (wholesome)
- 17 Danish Guard (he loses it)
- 24 Speed's last bark (quick hit)

## Still unknown (needs the videos, not the transcripts)

Font, caption look, colours, hook text, zooms, music and the cam layout can't be seen in text.
