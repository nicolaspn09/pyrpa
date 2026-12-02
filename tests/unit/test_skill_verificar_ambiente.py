import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch


SCRIPT_PATH = (
    Path(__file__).resolve().parents[2]
    / ".claude"
    / "skills"
    / "pyrpa-skills"
    / "scripts"
    / "verificar_ambiente.py"
)


def _carregar_modulo():
    spec = importlib.util.spec_from_file_location("verificar_ambiente_skill", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_versao_framework_detecta_pyrpa_framework_oficial():
    mod = _carregar_modulo()
    with patch.object(mod, "versao_pacote", side_effect=lambda n: "0.1.0" if n == "pyrpa-framework" else None):
        versao, dist = mod.versao_framework()
    assert versao == "0.1.0"
    assert dist == "pyrpa-framework"


def test_verificar_framework_detecta_colisao_com_pacote_terceiros_pyrpa():
    mod = _carregar_modulo()
    mod.itens.clear()

    def fake_versao(nome: str):
        return "1.2.3" if nome == "pyrpa" else None

    def fake_tem_modulo(nome: str):
        return nome in {"pyrpa", "typer", "rich", "pydantic", "yaml", "jinja2", "dotenv"}

    with patch.object(mod, "versao_pacote", side_effect=fake_versao), \
         patch.object(mod, "tem_modulo", side_effect=fake_tem_modulo):
        mod.verificar_framework()

    fw_itens = [i for i in mod.itens if i["item"] == "pyrpa-framework instalado"]
    assert len(fw_itens) == 1
    assert fw_itens[0]["status"] == "FALTA"
    assert "terceiros" in fw_itens[0]["detalhe"]
    assert "uninstall pyrpa -y" in fw_itens[0]["correcao"]
    assert "pyrpa-framework" in fw_itens[0]["correcao"]


def test_verificar_framework_ausente_recomenda_pypi_oficial():
    mod = _carregar_modulo()
    mod.itens.clear()

    with patch.object(mod, "versao_pacote", return_value=None), \
         patch.object(mod, "tem_modulo", return_value=False):
        mod.verificar_framework()

    fw_itens = [i for i in mod.itens if i["item"] == "pyrpa-framework instalado"]
    assert len(fw_itens) == 1
    assert fw_itens[0]["status"] == "FALTA"
    assert "install pyrpa-framework" in fw_itens[0]["correcao"]
    assert "não está no PyPI" not in fw_itens[0]["correcao"]


def test_verificar_base_aceita_python_310_e_rejeita_39():
    mod = _carregar_modulo()

    mod.itens.clear()
    with patch.object(mod.sys, "version_info", type("V", (), {"major": 3, "minor": 10, "micro": 14, "__ge__": lambda s, o: (3, 10) >= o})()):
        mod.verificar_base()
    py_item = next(i for i in mod.itens if "Python 3.10" in i["item"])
    assert py_item["status"] == "OK"

    mod.itens.clear()
    with patch.object(mod.sys, "version_info", type("V", (), {"major": 3, "minor": 9, "micro": 18, "__ge__": lambda s, o: (3, 9) >= o})()):
        mod.verificar_base()
    py_item_39 = next(i for i in mod.itens if "Python 3.10" in i["item"])
    assert py_item_39["status"] == "FALTA"


def test_cli_script_json_detecta_pyrpa_framework_instalado():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--modulos", "excel,pdf,banco,ia", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    payload = json.loads(proc.stdout)
    assert payload["pyrpa"] == "0.1.0"
    fw = next(i for i in payload["itens"] if i["item"] == "pyrpa-framework instalado")
    assert fw["status"] == "OK"
    recursos = next(i for i in payload["itens"] if i["item"] == "pyrpa com os recursos esperados pela skill")
    assert recursos["status"] == "OK"
