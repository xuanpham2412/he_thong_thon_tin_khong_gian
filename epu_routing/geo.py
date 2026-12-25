"""Geodesic distance and map projection utilities for the EPU routing system.

Implements:
- Spherical Haversine distance (R = 6,371,000 m) used as edge weight & A* heuristic.
- Ellipsoidal Vincenty inverse formula (WGS-84) for geodetic verification.
- Transverse Mercator projection to UTM Zone 48N (EPSG:32648) and
  VN-2000 3-degree zone for Hanoi (central meridian 105E, k0 = 0.9999).
"""

from __future__ import annotations

import math
from typing import Tuple

EARTH_RADIUS_M = 6_371_000.0

# WGS-84 ellipsoid constants
WGS84_A = 6_378_137.0
WGS84_F = 1.0 / 298.257223563
WGS84_B = WGS84_A * (1.0 - WGS84_F)


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters using Haversine (R = 6,371,000 m)."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    sin_dp = math.sin(d_phi * 0.5)
    sin_dl = math.sin(d_lam * 0.5)
    a = sin_dp * sin_dp + math.cos(phi1) * math.cos(phi2) * sin_dl * sin_dl
    # Clamp to [0, 1] to guard against floating-point overshoot near antipodes.
    a = min(1.0, max(0.0, a))
    return 2.0 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def vincenty_m(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    max_iter: int = 200,
    tol: float = 1e-12,
) -> float:
    """Compute ellipsoidal geodesic distance in meters on WGS-84 via Vincenty's inverse."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    u1 = math.atan((1.0 - WGS84_F) * math.tan(phi1))
    u2 = math.atan((1.0 - WGS84_F) * math.tan(phi2))
    dlon = math.radians(lon2 - lon1)

    sin_u1, cos_u1 = math.sin(u1), math.cos(u1)
    sin_u2, cos_u2 = math.sin(u2), math.cos(u2)

    lam = dlon
    for _ in range(max_iter):
        sin_lam = math.sin(lam)
        cos_lam = math.cos(lam)
        sin_sigma = math.hypot(
            cos_u2 * sin_lam,
            cos_u1 * sin_u2 - sin_u1 * cos_u2 * cos_lam,
        )
        if sin_sigma == 0.0:
            return 0.0
        cos_sigma = sin_u1 * sin_u2 + cos_u1 * cos_u2 * cos_lam
        sigma = math.atan2(sin_sigma, cos_sigma)
        sin_alpha = (cos_u1 * cos_u2 * sin_lam) / sin_sigma
        cos2_alpha = 1.0 - sin_alpha * sin_alpha
        cos_2sigma_m = (
            cos_sigma - 2.0 * sin_u1 * sin_u2 / cos2_alpha
            if cos2_alpha != 0.0
            else 0.0
        )
        c_term = (WGS84_F / 16.0) * cos2_alpha * (4.0 + WGS84_F * (4.0 - 3.0 * cos2_alpha))
        lam_prev = lam
        lam = dlon + (1.0 - c_term) * WGS84_F * sin_alpha * (
            sigma
            + c_term
            * sin_sigma
            * (cos_2sigma_m + c_term * cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m))
        )
        if abs(lam - lam_prev) <= tol:
            break
    else:
        return haversine_m(lat1, lon1, lat2, lon2)

    u_sq = cos2_alpha * (WGS84_A * WGS84_A - WGS84_B * WGS84_B) / (WGS84_B * WGS84_B)
    cap_a = 1.0 + (u_sq / 16384.0) * (
        4096.0 + u_sq * (-768.0 + u_sq * (320.0 - 175.0 * u_sq))
    )
    cap_b = (u_sq / 1024.0) * (256.0 + u_sq * (-128.0 + u_sq * (74.0 - 47.0 * u_sq)))
    d_sigma = (
        cap_b
        * sin_sigma
        * (
            cos_2sigma_m
            + (cap_b / 4.0)
            * (
                cos_sigma * (-1.0 + 2.0 * cos_2sigma_m * cos_2sigma_m)
                - (cap_b / 6.0)
                * cos_2sigma_m
                * (-3.0 + 4.0 * sin_sigma * sin_sigma)
                * (-3.0 + 4.0 * cos_2sigma_m * cos_2sigma_m)
            )
        )
    )
    return WGS84_B * cap_a * (sigma - d_sigma)


def _transverse_mercator(
    lat: float,
    lon: float,
    lon0_deg: float,
    k0: float,
    a: float = WGS84_A,
    f: float = WGS84_F,
    false_easting: float = 500_000.0,
    false_northing: float = 0.0,
) -> Tuple[float, float]:
    """Project geodetic (lat, lon) in degrees to Transverse Mercator (Easting, Northing)."""
    phi = math.radians(lat)
    lam = math.radians(lon)
    lam0 = math.radians(lon0_deg)

    e2 = f * (2.0 - f)
    ep2 = e2 / (1.0 - e2)

    sin_phi = math.sin(phi)
    cos_phi = math.cos(phi)
    tan_phi = math.tan(phi)

    n = a / math.sqrt(1.0 - e2 * sin_phi * sin_phi)
    t = tan_phi * tan_phi
    c = ep2 * cos_phi * cos_phi
    big_a = cos_phi * (lam - lam0)

    e4 = e2 * e2
    e6 = e4 * e2
    m = a * (
        (1.0 - e2 / 4.0 - 3.0 * e4 / 64.0 - 5.0 * e6 / 256.0) * phi
        - (3.0 * e2 / 8.0 + 3.0 * e4 / 32.0 + 45.0 * e6 / 1024.0) * math.sin(2.0 * phi)
        + (15.0 * e4 / 256.0 + 45.0 * e6 / 1024.0) * math.sin(4.0 * phi)
        - (35.0 * e6 / 3072.0) * math.sin(6.0 * phi)
    )

    a2 = big_a * big_a
    a3 = a2 * big_a
    a4 = a3 * big_a
    a5 = a4 * big_a
    a6 = a5 * big_a

    easting = false_easting + k0 * n * (
        big_a
        + (1.0 - t + c) * a3 / 6.0
        + (5.0 - 18.0 * t + t * t + 72.0 * c - 58.0 * ep2) * a5 / 120.0
    )
    northing = false_northing + k0 * (
        m
        + n
        * tan_phi
        * (
            a2 / 2.0
            + (5.0 - t + 9.0 * c + 4.0 * c * c) * a4 / 24.0
            + (61.0 - 58.0 * t + t * t + 600.0 * c - 330.0 * ep2) * a6 / 720.0
        )
    )
    return easting, northing


def latlon_to_utm48n(lat: float, lon: float) -> Tuple[float, float]:
    """Convert WGS-84 (lat, lon) to UTM Zone 48N (EPSG:32648) coordinates in meters."""
    return _transverse_mercator(lat, lon, lon0_deg=105.0, k0=0.9996)


def wgs84_to_vn2000_geodetic(lat: float, lon: float, h: float = 0.0) -> Tuple[float, float]:
    """Transform WGS-84 geodetic coordinates to VN-2000 datum using 7-parameter Helmert.

    Uses the standard Vietnam datum transformation parameters (VN-2000 -> WGS-84 inverse):
    dx = -191.90441429 m, dy = -39.30318279 m, dz = -111.45032835 m,
    rx = -0.00928836", ry = +0.01975479", rz = -0.00427372", ds = +0.252906278 ppm
    (EPSG:1076 Coordinate Frame convention inverted for WGS-84 -> VN-2000).
    """
    e2 = WGS84_F * (2.0 - WGS84_F)
    phi = math.radians(lat)
    lam = math.radians(lon)
    sin_p, cos_p = math.sin(phi), math.cos(phi)
    sin_l, cos_l = math.sin(lam), math.cos(lam)
    nu = WGS84_A / math.sqrt(1.0 - e2 * sin_p * sin_p)

    x_wgs = (nu + h) * cos_p * cos_l
    y_wgs = (nu + h) * cos_p * sin_l
    z_wgs = (nu * (1.0 - e2) + h) * sin_p

    # Forward VN-2000 -> WGS-84 (EPSG:1076, Coordinate Frame convention):
    # X_wgs = tx + (1+ds) * (X_vn + rz*Y_vn - ry*Z_vn)
    arcsec_to_rad = math.pi / (180.0 * 3600.0)
    tx_fwd = -191.90441429
    ty_fwd = -39.30318279
    tz_fwd = -111.45032835
    rx = -0.00928836 * arcsec_to_rad
    ry = 0.01975479 * arcsec_to_rad
    rz = -0.00427372 * arcsec_to_rad
    s_inv = 1.0 / (1.0 + 0.252906278e-6)

    # Exact inverse of Coordinate Frame small-angle rotation matrix (transpose):
    dx = x_wgs - tx_fwd
    dy = y_wgs - ty_fwd
    dz = z_wgs - tz_fwd
    x_vn = s_inv * (dx - rz * dy + ry * dz)
    y_vn = s_inv * (rz * dx + dy - rx * dz)
    z_vn = s_inv * (-ry * dx + rx * dy + dz)

    # Bowring's method to convert ECEF (x_vn, y_vn, z_vn) back to geodetic (lat, lon)
    p = math.hypot(x_vn, y_vn)
    lam_vn = math.atan2(y_vn, x_vn)
    ep2 = e2 / (1.0 - e2)
    theta = math.atan2(z_vn * WGS84_A, p * WGS84_B)
    sin_t, cos_t = math.sin(theta), math.cos(theta)
    phi_vn = math.atan2(
        z_vn + ep2 * WGS84_B * sin_t * sin_t * sin_t,
        p - e2 * WGS84_A * cos_t * cos_t * cos_t,
    )
    return math.degrees(phi_vn), math.degrees(lam_vn)


def latlon_to_vn2000_hn(lat: float, lon: float) -> Tuple[float, float]:
    """Convert WGS-84 (lat, lon) to VN-2000 3-degree Hanoi plane coordinates (Easting, Northing).

    Central meridian 105E, scale factor k0 = 0.9999, FE = 500,000 m, FN = 0 m.
    """
    vn_lat, vn_lon = wgs84_to_vn2000_geodetic(lat, lon)
    return _transverse_mercator(vn_lat, vn_lon, lon0_deg=105.0, k0=0.9999)


def planar_distance_m(x1: float, y1: float, x2: float, y2: float) -> float:
    """Euclidean distance in meters between two projected plane coordinates."""
    return math.hypot(x2 - x1, y2 - y1)


def bbox_area_km2(minlat: float, minlon: float, maxlat: float, maxlon: float) -> float:
    """Compute approximate area of a lat/lon bounding box in square kilometers."""
    mid_lat = 0.5 * (minlat + maxlat)
    width_m = haversine_m(mid_lat, minlon, mid_lat, maxlon)
    height_m = haversine_m(minlat, minlon, maxlat, minlon)
    return (width_m * height_m) / 1_000_000.0
