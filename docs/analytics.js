// Google consent defaults must be set before GTM starts, so GTM loads here
// rather than through integrations.gtm.
(function () {
  var PERFORMANCE = "C0002"; // OneTrust Performance: analytics_storage
  var TARGETING = "C0004"; // OneTrust Targeting: ad_storage, ad_user_data, ad_personalization

  // Apply a saved Reject before OneTrust has loaded.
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
    if (!(error instanceof URIError)) {
      throw error;
    }
    savedGroups = "";
  }

  function rejectedEarlier(group) {
    return new RegExp("(?:^|,)" + group + ":0(?:,|$)").test(savedGroups);
  }

  // Same defaults as arize.com. OneTrust updates them once it loads.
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

  window.dataLayer.push({ "gtm.start": new Date().getTime(), event: "gtm.js" });
  var gtm = document.createElement("script");
  gtm.async = true;
  gtm.src = "https://www.googletagmanager.com/gtm.js?id=GTM-W96XM35";
  document.head.appendChild(gtm);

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

  // Listen instead of setting OptanonWrapper, which Mintlify's integration may use.
  window.addEventListener("OneTrustGroupsUpdated", loadAllowed);
  loadAllowed();

  function loadScarf() {
    var img = document.createElement("img");
    img.src = "https://static.scarf.sh/a.png?x-pxid=6bd245a7-3214-444b-a83b-24f73272b4ba";
    img.referrerPolicy = "no-referrer-when-downgrade";
    img.id = "scarf-sh-analytics";
    img.alt = "";
    document.body.appendChild(img);
  }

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
