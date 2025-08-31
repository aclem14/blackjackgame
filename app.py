from flask import Flask, render_template, redirect, url_for, session
import random

app = Flask(__name__)
app.secret_key = "supersecretkey"


# ---------- Card / Deck Utilities ----------
def new_deck():
    suits = ['hearts', 'diamonds', 'clubs', 'spades']
    ranks = ['2','3','4','5','6','7','8','9','10','jack','queen','king','ace']
    deck = []
    for s in suits:
        for r in ranks:
            deck.append({
                "rank": r.capitalize(),
                "suit": s.capitalize(),
                "image": f"cards/{r}_of_{s}.png"
            })
    random.shuffle(deck)
    return deck


def hand_value(hand):
    value, aces = 0, 0
    for c in hand:
        if c["rank"] in ["J", "Q", "K", "Jack", "Queen", "King"]:
            value += 10
        elif c["rank"] in ["A", "Ace"]:
            value += 11
            aces += 1
        else:
            value += int(c["rank"])
    while value > 21 and aces:
        value -= 10
        aces -= 1
    return value


# ---------- Routes ----------
@app.route("/")
def index():
    # Fresh game setup
    if "deck" not in session:
        session["deck"] = new_deck()
        session["dealer"] = [session["deck"].pop(), session["deck"].pop()]
        player_hand = [session["deck"].pop(), session["deck"].pop()]
        session["player_hands"] = [player_hand]   # list of hands
        session["active_hand"] = 0
        session["dealer_hidden"] = True
        session["game_over"] = False
        session["results"] = []
        session["blackjack_message"] = None

        # Initialize scoreboard if not present
        if "score" not in session:
            session["score"] = {"wins": 0, "losses": 0, "ties": 0}

        print(">>> NEW GAME <<<")
        print("Player start:", [c["rank"] + " of " + c["suit"] for c in player_hand])
        print("Dealer start:", [c["rank"] + " of " + c["suit"] for c in session["dealer"]])

        # --- Check for Blackjack immediately ---
        player_val = hand_value(player_hand)
        dealer_val = hand_value(session["dealer"])
        if player_val == 21 and dealer_val == 21:
            session["game_over"] = True
            session["dealer_hidden"] = False
            session["blackjack_message"] = "Both Player and Dealer have Blackjack! It's a Tie!"
            session["score"]["ties"] += 1
        elif player_val == 21:
            session["game_over"] = True
            session["dealer_hidden"] = False
            session["blackjack_message"] = "BLACKJACK! Player Wins!"
            session["score"]["wins"] += 1
        elif dealer_val == 21:
            session["game_over"] = True
            session["dealer_hidden"] = False
            session["blackjack_message"] = "BLACKJACK! Dealer Wins!"
            session["score"]["losses"] += 1

    dealer_hidden = session.get("dealer_hidden", True)
    game_over = session.get("game_over", False)

    dealer_value = (
        hand_value(session.get("dealer", []))
        if not dealer_hidden
        else hand_value([session.get("dealer", [{}])[0]])
    )

    # Can the player split? (must be identical rank, no game over, first hand only)
    can_split = False
    if (
        not game_over
        and len(session.get("player_hands", [[]])) == 1
        and len(session["player_hands"][0]) == 2
    ):
        c1, c2 = session["player_hands"][0]
        if c1["rank"] == c2["rank"]:
            can_split = True

    return render_template(
        "index.html",
        dealer=session.get("dealer", []),
        player_hands=session.get("player_hands", [[]]),
        hand_values=[hand_value(h) for h in session.get("player_hands", [[]])],
        active_hand=session.get("active_hand", 0),
        dealer_value=dealer_value,
        dealer_hidden=dealer_hidden,
        game_over=game_over,
        blackjack_message=session.get("blackjack_message"),
        results=session.get("results", []),
        can_split=can_split,
        score=session.get("score", {"wins": 0, "losses": 0, "ties": 0})
    )


@app.route("/hit")
def hit():
    if "deck" not in session or "player_hands" not in session:
        return redirect(url_for("reset"))

    if not session.get("game_over", False):
        deck = session["deck"]
        hands = session["player_hands"]
        active = session["active_hand"]

        if deck:
            card = deck.pop()
            hands[active].append(card)
            session["deck"] = deck
            session["player_hands"] = hands
            print(f">>> HIT: Hand {active+1} drew {card['rank']} of {card['suit']}")

        if hand_value(hands[active]) > 21:  # bust
            print(f">>> Hand {active+1} busted")
            if active + 1 < len(hands):
                session["active_hand"] += 1
            else:
                return redirect(url_for("stand"))

    return redirect(url_for("index"))


@app.route("/stand")
def stand():
    if "player_hands" not in session:
        return redirect(url_for("reset"))

    active = session["active_hand"]
    if active + 1 < len(session["player_hands"]):
        # Move to next hand
        session["active_hand"] += 1
    else:
        # Dealer plays
        session["dealer_hidden"] = False
        while hand_value(session["dealer"]) < 17:
            card = session["deck"].pop()
            session["dealer"].append(card)
            print(f">>> DEALER DREW {card['rank']} of {card['suit']}")
        session["game_over"] = True

        # Determine results for each hand
        dealer_val = hand_value(session["dealer"])
        results = []
        score = session["score"]

        for i, hand in enumerate(session["player_hands"]):
            pv = hand_value(hand)
            if pv > 21:
                results.append(f"Hand {i+1}: Busted, Dealer Wins")
                score["losses"] += 1
            elif dealer_val > 21 or pv > dealer_val:
                results.append(f"Hand {i+1}: Player Wins")
                score["wins"] += 1
            elif dealer_val > pv:
                results.append(f"Hand {i+1}: Dealer Wins")
                score["losses"] += 1
            else:
                results.append(f"Hand {i+1}: Tie")
                score["ties"] += 1

        session["results"] = results
        session["score"] = score

    return redirect(url_for("index"))


@app.route("/split")
def split():
    if "player_hands" not in session or len(session["player_hands"]) != 1:
        return redirect(url_for("index"))

    hand = session["player_hands"][0]
    if len(hand) != 2 or hand[0]["rank"] != hand[1]["rank"]:
        return redirect(url_for("index"))

    deck = session["deck"]
    c1, c2 = hand
    hand1 = [c1, deck.pop()]
    hand2 = [c2, deck.pop()]

    session["player_hands"] = [hand1, hand2]
    session["active_hand"] = 0
    session["deck"] = deck

    print(">>> SPLIT: Player now has two hands")
    return redirect(url_for("index"))


@app.route("/playagain")
def playagain():
    # Keep scoreboard but reset game state
    score = session.get("score", {"wins": 0, "losses": 0, "ties": 0})
    session.clear()
    session["score"] = score
    return redirect(url_for("index"))


@app.route("/reset")
def reset():
    # Full reset including scoreboard
    session.clear()
    print(">>> FULL GAME RESET <<<")
    return redirect(url_for("index"))


# ---------- Run ----------
if __name__ == "__main__":
    app.run(debug=True)
