"""The Pricing page and the Premium feature (sharing a route)."""
import time
import urllib.parse

import streamlit as st

import payments
import ui


def route_query():
    """The current route as URL parameters, or "" if no route is chosen."""
    ss = st.session_state
    if not (ss.start and ss.end):
        return ""
    point = lambda p: f"{p[0]:.5f},{p[1]:.5f}"
    return urllib.parse.urlencode({"from": point(ss.start), "to": point(ss.end), "t": ss.walk_time}, safe=",:")


def read_link(in_area, pin, walk_times):
    """Runs once per browser session: opens a shared route, and checks a payment on return from Polar."""
    ss = st.session_state
    if ss.get("_link_read"):
        return
    ss._link_read = True
    q = st.query_params
    try:
        start = tuple(float(x) for x in q["from"].split(","))
        end = tuple(float(x) for x in q["to"].split(","))
        if len(start) == len(end) == 2 and in_area(start) and in_area(end):
            ss.start, ss.end = start, end
            ss.from_pick = ss.to_pick = pin
            ss.page = "Route Planner"
            if q.get("t") in walk_times:
                ss.walk_time = q["t"]
    except (KeyError, ValueError):
        pass
    cid = q.get("checkout_id")
    if cid and payments.configured():
        with st.spinner("Confirming your payment..."):
            status = payments.checkout_status(cid)
            for _ in range(4):  # Polar can need a few seconds to move from confirmed to succeeded
                if status != "processing":
                    break
                time.sleep(2)
                status = payments.checkout_status(cid)
        ss.premium = status == "paid"
        ss.payment_status = status
        if status == "paid":
            ss.toast = "Payment received. SafePath Premium is unlocked."
        if not (status == "paid" and ss.start and ss.end):
            ss.page = "Pricing"


def _start_checkout():
    ss = st.session_state
    ss.checkout_url = ss.checkout_error = None
    try:
        ss.checkout_url = payments.create_checkout(route_query())
    except Exception as e:
        ss.checkout_error = f"The payment page could not be opened ({type(e).__name__}). Please try again."


def _plan(name, price, period, features, highlight=False):
    st.markdown(
        f'<div class="plan{" on" if highlight else ""}"><div class="lbl">{name}</div>'
        f'<div class="price"><b>{price}</b><span>{period}</span></div>'
        + "".join(ui.check(f) for f in features) + '</div>', unsafe_allow_html=True)


def page():
    ss = st.session_state
    status = ss.get("payment_status")
    if status == "processing":
        st.info("Your payment is still being processed. Refresh this page in a minute.")
    elif status == "unpaid":
        st.warning("That payment was not completed, so Premium is not unlocked. You can try again below.")
    free, premium, business = st.columns(3, gap="medium")
    with free, st.container(border=True, height="stretch"):
        _plan("Free", "$0", "forever", ["Safest and shortest walking routes", "Safety score for every route",
                                          "Dark spot and well-lit reports", "AI lighting analysis of night photos"])
        st.button("Start walking", on_click=lambda: ss.update(page="Route Planner"), width="stretch")
    with premium, st.container(border=True, height="stretch"):
        _plan("Premium", "$2.99", "per month", ["Everything in Free", "Share your route with family or friends",
                                                "One tap to send it on WhatsApp",
                                                "They open the same route, no account needed"], highlight=True)
        if ss.get("premium"):
            st.button("Premium is active", disabled=True, width="stretch")
        elif not payments.configured():
            st.button("Payments open soon", disabled=True, width="stretch")
        elif ss.get("checkout_url"):
            st.link_button("Continue to secure payment  →", ss.checkout_url, type="primary", width="stretch")
        else:
            st.button("Upgrade to Premium", type="primary", on_click=_start_checkout, width="stretch")
        if ss.get("checkout_error"):
            st.error(ss.checkout_error)
    with business, st.container(border=True, height="stretch"):
        _plan("Business", "From $59", "per month", ["For hotels, employers, campuses and municipalities",
                                                         "Map of reported dark spots",
                                                         "List of streets that need lighting",
                                                         "Accounts for staff"])
        st.button("Coming later", disabled=True, width="stretch")
    with st.container(border=True):
        st.markdown(ui.card_title("How payment works", "shield"), unsafe_allow_html=True)
        items = (ui.check("Safety is never behind the paywall: routes, scores and reports are free.")
                 + ui.check("Payments are handled by Polar, a merchant of record. You enter your card on Polar's "
                            "secure page, SafePath never sees it.")
                 + ui.check("Premium unlocks only after SafePath's server has confirmed the payment with Polar."))
        if payments.configured() and payments.is_sandbox():
            items += ui.check("<b>Test mode:</b> no real money is charged. Use card <b>4242 4242 4242 4242</b>, "
                              "any future date and any CVC.", True)
        st.markdown(items, unsafe_allow_html=True)


def share_card():
    """Shown next to a planned route: the share link for Premium, an upgrade prompt otherwise."""
    ss = st.session_state
    if not payments.configured():
        return
    with st.container(border=True):
        st.markdown(ui.card_title("Share this route", "users"), unsafe_allow_html=True)
        if ss.get("premium"):
            link = payments.app_url() + "?" + route_query()
            st.markdown('<div class="sub">Send it to someone who should know how you are getting home.</div>',
                        unsafe_allow_html=True)
            st.code(link, language=None, wrap_lines=True)
            text = urllib.parse.quote("I'm walking home on this route: " + link)
            st.link_button("Send on WhatsApp", "https://wa.me/?text=" + text, type="primary", width="stretch")
        else:
            st.markdown('<div class="sub">Let family or friends see the route you are taking home. '
                        'Included in SafePath Premium.</div>', unsafe_allow_html=True)
            st.button("Unlock with Premium", on_click=lambda: ss.update(page="Pricing", checkout_url=None),
                      width="stretch")
