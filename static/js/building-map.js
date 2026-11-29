(function () {
  "use strict";

  const mapElement = document.getElementById("building-map");
  const status = document.getElementById("building-map-status");
  if (!mapElement) return;
  if (!window.L) {
    mapElement.hidden = true;
    status.textContent = "The map could not load. Use the mapped buildings list below.";
    return;
  }

  const pins = JSON.parse(document.getElementById("building-map-pins").textContent);
  const map = L.map(mapElement);
  const markers = pins.map((pin) => {
    const popup = document.createElement("div");
    const address = document.createElement("strong");
    const rating = document.createElement("p");
    const link = document.createElement("a");
    address.textContent = pin.address;
    rating.className = "mb-2";
    rating.textContent = pin.rating === null ? "No ratings yet" : `Overall rating: ${pin.rating.toFixed(1)}/5`;
    link.href = pin.url;
    link.textContent = "View building";
    popup.append(address, rating, link);
    return L.marker([pin.latitude, pin.longitude], {alt: pin.address})
      .bindPopup(popup)
      .addTo(map);
  });
  map.fitBounds(L.featureGroup(markers).getBounds(), {padding: [32, 32], maxZoom: 15});

  function showBasemapError() {
    status.textContent = "The basemap could not fully load. Building pins and the list are still available.";
  }

  if (typeof L.maplibreGL !== "function") {
    showBasemapError();
    return;
  }

  try {
    const basemap = L.maplibreGL({
      style: "https://tiles.openfreemap.org/styles/positron",
      attributionControl: false,
    }).addTo(map);
    basemap.getMaplibreMap().on("error", showBasemapError);
  } catch {
    showBasemapError();
  }
})();
