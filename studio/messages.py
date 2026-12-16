"""Ready-to-paste WhatsApp messages (Tanglish)."""
from . import config


def price_list(launch_price):
    p = config.PACKAGES
    std = f"₹{launch_price} (launch offer, was ₹{p['standard']['price']})" if launch_price != p['standard']['price'] else f"₹{p['standard']['price']}"
    return (f"Starter ₹{p['starter']['price']} (1 min song, audio)\n"
            f"Standard {std} (full song + lyric video)\n"
            f"Premium ₹{p['premium']['price']} (song + photo video, 24 hr)\n"
            f"Creator Intro ₹{p['creator']['price']}\n"
            f"{config.ADVANCE_PCT}% advance UPI-la, balance preview-ku apram.")


def advance_request(order):
    adv = int(int(order["price"]) * config.ADVANCE_PCT / 100)
    return (f"Hi {order['customer']}! {order['recipient']}-ku song confirm. "
            f"Total ₹{order['price']}. Advance ₹{adv} UPI pannunga, start pannidren. "
            f"{config.PACKAGES[order['package']]['hours']} hrs-la preview varum.")


def preview_sent(order):
    bal = int(order["price"]) - int(order.get("advance_paid") or 0)
    return (f"Preview ready! 20 sec watermark version anuppiruken. "
            f"Pidicha balance ₹{bal} UPI pannunga, full song"
            + (" + lyric video" if config.PACKAGES[order['package']]['video'] else "")
            + " udane anupperen. Changes venumna ore message-la sollunga (1 revision included).")


def delivered(order):
    return (f"Unga song ready! {order['recipient']}-ku pidikkum nu nambaren. "
            f"Friends-ku refer panna, avanga order pannina unga next order-ku ₹100 off. "
            f"2 line review anuppa mudiyuma? Permission kudutha mattum post panren.")
