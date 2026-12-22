// Tracking for the docs, gated by the visitor's OneTrust cookie choices.
//
// OneTrust (integrations.onetrust in docs.json) shows the cookie banner and records the
// choices, using the same arize.com script as the main site, so a choice made on either one
// applies to both. This file then:
//
// 1. Sets Google consent mode defaults, then loads Google Tag Manager (GTM-W96XM35). GTM is
//    loaded here rather than through integrations.gtm so the defaults are in place before
//    it starts. Google tags follow these signals themselves; the non-Google tags in the
//    container (HubSpot, Hotjar, Reo, LinkedIn) have consent requirements set in GTM.
// 2. Loads Scarf and Reo only once the visitor allows them.
//
// OneTrust categories: C0002 Performance (analytics_storage), C0004 Targeting (ad_storage,
// ad_user_data, ad_personalization).
//
// Keep this in one file: Mintlify runs custom .js files in no guaranteed order.
(function () {
  var PERFORMANCE = "C0002";
  var TARGETING = "C0004";

  // A choice the visitor saved earlier, read from OneTrust's cookie, so the defaults below
  // already apply a Reject before OneTrust has loaded.
  var savedGroups = "";
  try {
    var match = document.cookie.match(/(?:^|;\s*)OptanonConsent=([^;]*)/);
    if (match) {
      var value = match[1];
      if (value.indexOf("groups=") === -1) {
        value = decodeURIComponent(value);
      }
      savedGroups = new URLSearchParams(value).get("groups") || "";
    }
  } catch (error) {
    // A malformed cookie value: fall back to the region defaults alone.
    if (!(error instanceof URIError)) {
      throw error;
    }
    savedGroups = "";
  }

  function rejectedEarlier(group) {
    return new RegExp("(?:^|,)" + group + ":0(?:,|$)").test(savedGroups);
  }

  // Google consent mode defaults, the same as arize.com: granted except in the regions
  // below, which start denied, and denied for a category the visitor already rejected.
  // OneTrust updates these once it reads the visitor's choices.
  window.dataLayer = window.dataLayer || [];
  function gtag() {
    window.dataLayer.push(arguments);
  }
  if (typeof window.gtag !== "function") {
    window.gtag = gtag;
  }

  var ads = rejectedEarlier(TARGETING) ? "denied" : "granted";
  var analytics = rejectedEarlier(PERFORMANCE) ? "denied" : "granted";
  gtag("consent", "default", {
    ad_storage: ads,
    analytics_storage: analytics,
    ad_user_data: ads,
    ad_personalization: ads,
    wait_for_update: 500,
  });
  gtag("consent", "default", {
    ad_storage: "denied",
    analytics_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    region: [
      "AE", "AT", "BE", "BG", "BR", "CA", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI",
      "FR", "GB", "GR", "HR", "HU", "IE", "IS", "IT", "LI", "LT", "LU", "LV", "MA", "ME",
      "MT", "NG", "NL", "NO", "PH", "PL", "PT", "QA", "RO", "SE", "SG", "SI", "SK", "TR",
      "UA", "UY", "VN",
    ],
    wait_for_update: 500,
  });

  // Google Tag Manager.
  window.dataLayer.push({ "gtm.start": new Date().getTime(), event: "gtm.js" });
  var gtm = document.createElement("script");
  gtm.async = true;
  gtm.src = "https://www.googletagmanager.com/gtm.js?id=GTM-W96XM35";
  document.head.appendChild(gtm);

  // Scripts outside GTM, each loaded once its categories are allowed. If OneTrust never
  // loads, they never load.
  var waiting = [
    { groups: [PERFORMANCE], load: loadScarf },
    { groups: [PERFORMANCE, TARGETING], load: loadReo },
  ];

  function allowed(group) {
    var active = window.OptanonActiveGroups;
    return typeof active === "string" && ("," + active + ",").indexOf("," + group + ",") !== -1;
  }

  function loadAllowed() {
    waiting = waiting.filter(function (item) {
      if (!item.groups.every(allowed)) {
        return true;
      }
      item.load();
      return false;
    });
  }

  // OneTrust fires this window event when it loads and each time the visitor changes their
  // choices. Mintlify's OneTrust integration may use OptanonWrapper itself, so this listens
  // for the event instead of replacing that callback.
  window.addEventListener("OneTrustGroupsUpdated", loadAllowed);
  loadAllowed();

  // Scarf.sh, to see how people reach the documentation.
  function loadScarf() {
    var img = document.createElement("img");
    img.src = "https://static.scarf.sh/a.png?x-pxid=6bd245a7-3214-444b-a83b-24f73272b4ba";
    img.referrerPolicy = "no-referrer-when-downgrade";
    img.id = "scarf-sh-analytics";
    img.alt = "";
    document.body.appendChild(img);
  }

  // Reo.dev, which identifies the companies visiting.
  function loadReo() {
    var clientID = "e465671c1b14374";
    var script = document.createElement("script");
    script.src = "https://static.reo.dev/" + clientID + "/reo.js";
    script.defer = true;
    script.onload = function () {
      Reo.init({ clientID: clientID });
    };
    document.head.appendChild(script);
  }
})();
