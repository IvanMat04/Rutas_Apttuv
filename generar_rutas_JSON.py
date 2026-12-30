from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List

CARPETAS_CATEGORIA = {"Lineas", "Formacion", "Incorporaciones-Retiros"}
CARPETAS_VISIBILIDAD = {"Rutas_visibles", "Rutas_No_visibles"}


def calcular_sha256_archivo(ruta_archivo: Path) -> str:
    """Calcula el hash SHA-256 en hexadecimal de un archivo."""
    hash_sha256 = hashlib.sha256()
    with ruta_archivo.open("rb") as flujo_entrada:
        for bloque in iter(lambda: flujo_entrada.read(65536), b""):
            hash_sha256.update(bloque)
    return hash_sha256.hexdigest()


def generar_indice_rutas(
    carpeta_repositorio: Path,
    archivo_salida: Path,
    url_raw_base: str,
    version: int = 2,
) -> Dict[str, Any]:
    """Recorre Lineas/, Formacion/ e Incorporaciones-Retiros/ y genera rutas.json con todas las rutas .gpx."""
    ruta_base = carpeta_repositorio.resolve()
    if not ruta_base.exists() or not ruta_base.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del repositorio: {ruta_base}")

    base_url = url_raw_base.strip().rstrip("/")
    rutas_detectadas: List[Dict[str, Any]] = []
    anterior = {}
    if archivo_salida.exists():
        anterior = json.loads(archivo_salida.read_text(encoding="utf-8"))
    nombres = {r["archivoGpx"]: r["nombre"] for r in anterior.get("rutas", [])}

    for elemento in sorted(ruta_base.rglob("*"), key=lambda ruta: ruta.as_posix().lower()):
        if not elemento.is_file() or elemento.suffix.lower() != ".gpx":
            continue

        partes_relativas = elemento.relative_to(ruta_base).parts
        # Estructura mínima: <Lineas|Formacion|Incorporaciones-Retiros>/<Rutas_visibles|Rutas_No_visibles>/archivo.gpx
        if len(partes_relativas) < 3:
            continue

        carpeta_categoria = partes_relativas[0]
        carpeta_visibilidad = partes_relativas[1]
        if (
            carpeta_categoria not in CARPETAS_CATEGORIA
            or carpeta_visibilidad not in CARPETAS_VISIBILIDAD
        ):
            continue

        ruta_relativa = elemento.relative_to(ruta_base).as_posix()
        es_visible = carpeta_visibilidad == "Rutas_visibles"
        subcarpetas = list(partes_relativas[2:-1])

        identificador = (
            ruta_relativa.removesuffix(".gpx")
            .replace("/", "__")
            .replace(" ", "_")
        )
        nombre_ruta = nombres.get(ruta_relativa) or elemento.stem.replace("_", " ").replace("-", " ").strip()
        url_gpx = f"{base_url}/{ruta_relativa}" if base_url else ruta_relativa
        sha256_archivo = calcular_sha256_archivo(elemento)

        rutas_detectadas.append({
            "identificador": identificador,
            "nombre": nombre_ruta,
            "categoria": carpeta_categoria,
            "visible": es_visible,
            "carpetaPrincipal": carpeta_visibilidad,
            "subcarpetas": subcarpetas,
            "archivoGpx": ruta_relativa,
            "urlGpx": url_gpx,
            "tamanoBytes": elemento.stat().st_size,
            "sha256": sha256_archivo,
        })

    total_lineas = sum(1 for r in rutas_detectadas if r["categoria"] == "Lineas")
    total_formacion = sum(1 for r in rutas_detectadas if r["categoria"] == "Formacion")
    tiene_formacion_visible = any(
        r["categoria"] == "Formacion" and r["visible"] for r in rutas_detectadas
    )

    indice_rutas: Dict[str, Any] = {
        "version": anterior.get("version", 1) + 1,
        "actualizadoEn": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totalRutas": len(rutas_detectadas),
        "totalLineas": total_lineas,
        "totalFormacion": total_formacion,
        "tieneFormacionVisible": tiene_formacion_visible,
        "rutas": rutas_detectadas,
    }

    destino = archivo_salida.resolve()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(indice_rutas, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return indice_rutas


if __name__ == "__main__":
    carpeta_repo = Path(__file__).resolve().parent
    salida_json = carpeta_repo / "rutas.json"
    url_raw_github = "https://raw.githubusercontent.com/IvanMat04/Rutas_Apttuv/main"

    resultado = generar_indice_rutas(
        carpeta_repositorio=carpeta_repo,
        archivo_salida=salida_json,
        url_raw_base=url_raw_github,
        version=2,
    )
    print(
        f"Generado {salida_json} con {resultado['totalRutas']} rutas "
        f"(Lineas: {resultado['totalLineas']}, Formacion: {resultado['totalFormacion']}, "
        f"Formacion visible: {resultado['tieneFormacionVisible']})."
    )