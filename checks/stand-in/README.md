# The stand-in

This isn't HollyHR. It's a small program that answers like HollyHR's connector, so the two HollyHR skills can be tested without anyone's real records.

- It runs on one computer, with a made-up company. There's no sign-in and it uses no network.
- `public-tools.json` holds four tools, copied word for word from HollyHR's [public description](https://app.hollyhr.com/.well-known/mcp/server-card.json) on 26 December 2026. How a change is approved comes from the [public guide](https://developers.hollyhr.com/mcp-protocol).
- It writes down every call. That log is how we know what was saved, and after which message.
- It covers one of the two ways a change can be approved: in the chat. Some apps show HollyHR's own approval form instead. We haven't tested that.

`python3 tools/ask_connected.py` holds the conversations. They're in [checks/questions](../questions).
