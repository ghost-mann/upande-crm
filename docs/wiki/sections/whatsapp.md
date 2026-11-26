What it is for. To hold WhatsApp conversations inside the CRM, tied to the Lead or Customer they concern — the same shape as the Mail section, for the channel a lot of this business actually runs on.

Where: Sidebar → WhatsApp

## Views available

| View | What it shows |
|---|---|
| Conversations | The conversation list keyed by contact, with unread counts, and the thread view. |
| Dashboard | Volume, direction, delivery outcomes and response behaviour. |

## What is on the screen

**A conversation list** — one row per contact, most recent first, unread marked.

**The thread** — inbound and outbound messages in order.

**Automatic CRM matching** — the phone number is matched to a Lead or Customer, so a conversation shows you who you are talking to.

## What you can do here

Send free text into an existing conversation.

Send one of the approved message templates.

See what a template actually said, rather than just its name.

> **This is a surface, not a separate integration**
> 
> The WhatsApp connection itself — the Meta Cloud API, the webhooks, the credentials — is owned by the platform's WhatsApp app and is unchanged. The CRM gives it a sales interface. Nothing about your existing WhatsApp setup moves or is duplicated.

> **Delivery failures are worth watching**
> 
> Outbound WhatsApp can fail for reasons outside the CRM — template approval, opt-in windows, number formatting. The Settings → Integrations tab reports the current failure rate explicitly, because a failure rate that only appears as small red marks deep inside individual threads is a failure rate nobody sees.

> **What it does not do**
> 
> Media and attachment sending, WhatsApp Flows, interactive button messages, and editing templates. Templates are created and approved in the underlying app; the CRM sends the approved ones.
