// Sidebar navigation model — mirrors the source page's static nav exactly.
//
// There used to be a `newDoctype` key on the Leads, Opportunities, Events and
// Calls groups. Nothing ever read it. The intent it stood for — creating a record
// from the section you are looking at — is now served by `components/CaptureBar`,
// which knows the hops as well as the creates, so the dead key is gone.
export const NAV = [
  {
    label: 'Dashboard',
    items: [{ type: 'item', section: 'overview', icon: 'dashboard', label: 'Overview' }],
  },
  {
    label: 'Mail',
    items: [
      {
        type: 'group', section: 'mail', icon: 'mail', label: 'Inbox', countKey: 'mail_unread',
        subs: [
          { table: 'unread', label: 'Unread', countKey: 'mail_unread' },
          { table: 'inbox', label: 'All inbox', countKey: 'mail_inbox' },
          { table: 'sent', label: 'Sent', countKey: 'mail_sent' },
          { table: 'starred', label: 'Starred' },
          { table: 'crm_leads', label: 'Lead emails' },
          { table: 'crm_opps', label: 'Opportunity emails' },
          { table: 'crm_customers', label: 'Customer emails' },
          { table: 'crm_quotations', label: 'Quotation emails' },
        ],
      },
    ],
  },
  {
    label: 'WhatsApp',
    items: [
      {
        type: 'group', section: 'wa', icon: 'chat', label: 'WhatsApp', countKey: 'wa_unread',
        subs: [
          { table: '', label: 'Conversations' },
          { table: 'dash', label: 'Dashboard' },
        ],
      },
    ],
  },
  {
    label: 'Pipeline',
    items: [
      { type: 'group', section: 'leads', icon: 'person_add', label: 'Leads',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'mine', label: 'My leads', mine: true }, { table: 'rows', label: 'All Leads' }, { table: 'emails', label: 'Emails' }] },
      { type: 'group', section: 'opps', icon: 'trending_up', label: 'Opportunities',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'board', label: 'Pipeline board' }, { table: 'mine', label: 'My opportunities', mine: true }, { table: 'rows', label: 'All Opportunities' }, { table: 'emails', label: 'Emails' }] },
      { type: 'group', section: 'quotes', icon: 'request_quote', label: 'Quotations',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'followup', label: 'Needs follow-up' }, { table: 'rows', label: 'All Quotations' }] },
      { type: 'group', section: 'prosp', icon: 'travel_explore', label: 'Prospects',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'mine', label: 'My prospects', mine: true }, { table: 'rows', label: 'All Prospects' }, { table: 'emails', label: 'Emails' }] },
      { type: 'group', section: 'cat', icon: 'menu_book', label: 'Catalogues',
        subs: [{ table: '', label: 'Catalogues' }, { table: 'interests', label: 'Interests' }] },
      { type: 'group', section: 'cust', icon: 'storefront', label: 'Customers',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'mine', label: 'My customers', mine: true }, { table: 'rows', label: 'All Customers' }, { table: 'top', label: 'Top Revenue' }, { table: 'emails', label: 'Emails' }] },
    ],
  },
  {
    label: 'Activity',
    items: [
      { type: 'group', section: 'evt', icon: 'event', label: 'Events & Tasks',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'calendar', label: 'Calendar' }, { table: 'mine_events', label: 'My events', mine: true }, { table: 'mine_todos', label: 'My tasks', mine: true }, { table: 'events', label: 'All Events' }, { table: 'todos', label: 'CRM Tasks' }, { table: 'emails', label: 'All Emails' }] },
      { type: 'group', section: 'visits', icon: 'handshake', label: 'Visits',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'rows', label: 'All Visits' }] },
      { type: 'group', section: 'calls', icon: 'call', label: 'Calls',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'rows', label: 'Call log' }, { table: 'mine', label: 'My calls', mine: true }] },
      { type: 'group', section: 'act', icon: 'bolt', label: 'Activity Log',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'rows', label: 'Recent (500)' }] },
    ],
  },
  {
    label: 'Service',
    items: [
      { type: 'group', section: 'claims', icon: 'report', label: 'Claims',
        subs: [{ table: '', label: 'Dashboard' }, { table: 'open', label: 'Open claims' }, { table: 'rows', label: 'All Claims' }] },
    ],
  },
  {
    label: 'Marketing',
    items: [
      { type: 'group', section: 'camp', icon: 'campaign', label: 'Campaigns',
        subs: [
          { table: '', label: 'Dashboard' },
          { table: 'rows', label: 'Campaigns' },
          { table: 'enrol', label: 'Enrolments' },
          { table: 'mine', label: 'My enrolments', mine: true },
          { table: 'audiences', label: 'Audiences' },
        ] },
    ],
  },
  {
    label: 'Territories',
    items: [
      { type: 'item', section: 'terr', icon: 'public', label: 'World Map' },
      { type: 'item', section: 'corr', icon: 'forward_to_inbox', label: 'Correspondence' },
    ],
  },
  {
    label: 'Analytics',
    items: [
      { type: 'group', section: 'anl', icon: 'insights', label: 'Sales Analytics',
        subs: [
          { table: '', label: 'Funnel' },
          { table: 'leads', label: 'Leads' },
          { table: 'opps', label: 'Opportunities' },
          { table: 'revenue', label: 'Quotes & revenue' },
        ] },
    ],
  },
  {
    label: 'Workspace',
    items: [
      { type: 'group', section: 'set', icon: 'settings', label: 'Settings',
        subs: [
          { table: '', label: 'General' },
          { table: 'modules', label: 'Modules' },
          { table: 'lists', label: 'Stages & lists' },
          { table: 'targets', label: 'Targets' },
          { table: 'pipeline', label: 'Pipeline' },
          { table: 'activity', label: 'Events & Tasks' },
          { table: 'wa', label: 'WhatsApp' },
          { table: 'catalogues', label: 'Catalogues' },
          { table: 'catalogue-setup', label: 'Catalogue setup' },
          { table: 'templates', label: 'Catalogue templates' },
          { table: 'theme', label: 'Theme' },
          { table: 'health', label: 'Integrations' },
        ] },
    ],
  },
];

// Reports is deliberately absent from NAV. The section is still registered in
// App.jsx and SECTION_META, so `select('rep', ...)` and any saved deep link
// still resolve — it is hidden from the sidebar, not removed from the app.

// Which module switch (upande_crm/modules.py) owns each section. Sections not
// listed — Overview, Customers, Settings — cannot be switched off.
export const SECTION_MODULE = {
  custpage: 'customer_page', leads: 'leads', opps: 'opps', prosp: 'prosp',
  mail: 'mail', wa: 'wa', calls: 'calls', evt: 'evt', act: 'act', camp: 'camp',
  anl: 'anl', rep: 'rep', terr: 'terr', corr: 'corr',
  quotes: 'quotations', claims: 'claims', visits: 'visits', cat: 'cat',
};

// True unless `modules` says this section's module is off. `modules` is null
// until the server answers; everything shows until then, and the endpoints
// refuse anything switched off regardless.
export function sectionOn(section, modules) {
  const key = SECTION_MODULE[section];
  return !key || !modules || modules[key] !== false;
}

// The nav an organisation's settings actually allow. Keep switch handling here
// rather than in the components, so the sidebar and the tab strip cannot
// disagree about what exists. Falls back to the legacy WhatsApp flag while the
// module map has not loaded.
export function visibleNav(org, modules) {
  const on = (section) => (modules
    ? sectionOn(section, modules)
    : section !== 'wa' || !org || !!org.whatsapp_enabled);
  return NAV
    .map((grp) => ({ ...grp, items: grp.items.filter((it) => on(it.section)) }))
    .filter((grp) => grp.items.length);
}
