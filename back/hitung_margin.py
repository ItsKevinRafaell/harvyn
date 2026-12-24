"""HARVYN — hitung_margin: 1 rumus untuk rencana (UC-2.1) & kenyataan (UC-4.1).

Semua uang rupiah bulat, susut desimal (0.05 = 5%).
"""
from dataclasses import dataclass


@dataclass
class InputMargin:
    kg_jual: float            # kg yang dijual ke pembeli (setelah susut dibayar)
    harga_jual_per_kg: float
    harga_beli_per_kg: float  # harga beli petani
    biaya_panen_per_kg: float = 0
    biaya_packing_per_kg: float = 0
    biaya_transport: float = 0  # flat per trip, bukan per kg


def hitung_margin(inp: InputMargin) -> int:
    """margin = pendapatan(setelah susut) − beli − panen − packing − transport."""
    pendapatan = inp.kg_jual * inp.harga_jual_per_kg
    biaya_variabel = inp.kg_jual * (
        inp.harga_beli_per_kg + inp.biaya_panen_per_kg + inp.biaya_packing_per_kg
    )
    return round(pendapatan - biaya_variabel - inp.biaya_transport)
