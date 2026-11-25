from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import Any, Literal

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from .errors import ManifestValidationError, UnsupportedManifestVersion

PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
CAPABILITY_TAG_RE = re.compile(r"^capability:[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")


class RequiresSpec(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    hard: list[str] = Field(default_factory=list)
    soft: list[str] = Field(default_factory=list)

    @field_validator("hard")
    @classmethod
    def _validate_hard(cls, v: list[str]) -> list[str]:
        if len(v) != len(set(v)):
            raise ValueError("requires.hard contains duplicate plugin ids")
        for pid in v:
            if not PLUGIN_ID_RE.match(pid):
                raise ValueError(f"invalid plugin id in requires.hard: {pid!r}")
        return v

    @field_validator("soft")
    @classmethod
    def _validate_soft(cls, v: list[str]) -> list[str]:
        if len(v) != len(set(v)):
            raise ValueError("requires.soft contains duplicate capability tags")
        for tag in v:
            if not CAPABILITY_TAG_RE.match(tag):
                raise ValueError(f"invalid capability tag in requires.soft: {tag!r}")
        return v


class ProvidesSpec(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    capabilities: list[str] = Field(default_factory=list)

    @field_validator("capabilities")
    @classmethod
    def _validate_caps(cls, v: list[str]) -> list[str]:
        if len(v) != len(set(v)):
            raise ValueError("provides.capabilities contains duplicate tags")
        for tag in v:
            if not CAPABILITY_TAG_RE.match(tag):
                raise ValueError(
                    f"invalid capability tag in provides.capabilities: {tag!r}"
                )
        return v


class StorageSpec(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    required: bool = True
    quota_mb: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def _quota_requires_storage(self) -> StorageSpec:
        if not self.required and self.quota_mb is not None:
            raise ValueError(
                "storage.quota_mb cannot be set when storage.required=false"
            )
        return self


class NetworkAllowlist(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    allow: list[str] = Field(..., min_length=1)


class PermissionsSpec(BaseModel):
    model_config = {"extra": "forbid", "frozen": True}
    fs_read: list[str] = Field(default_factory=list)
    fs_write: list[str] = Field(default_factory=list)
    network: bool | NetworkAllowlist = False
    env: list[str] = Field(default_factory=list)
    subprocess: bool = False
    allow_degraded_sandbox: bool = False


class PluginManifest(BaseModel):
    """manifest schema v1 的根模型。"""

    model_config = {"extra": "forbid", "frozen": True}

    id: str = Field(..., min_length=2, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    version: str
    description: str | None = Field(default=None, max_length=1024)
    author: str | None = Field(default=None, max_length=128)
    license: str | None = Field(default=None, max_length=64)

    execution: Literal["subprocess"] = "subprocess"

    entry_module: str = Field(..., min_length=1)
    entry_class: str = Field(..., min_length=1)

    requires: RequiresSpec = Field(default_factory=RequiresSpec)
    provides: ProvidesSpec = Field(default_factory=ProvidesSpec)

    startup_priority: int = Field(default=0, ge=-1000, le=1000)
    auto_start: bool = True

    manifest_version: str = "1.0"
    api_version: str = ">=1.0,<2.0"
    engines_host: str = ">=1.0,<2.0"

    storage: StorageSpec = Field(default_factory=StorageSpec)
    permissions: PermissionsSpec = Field(default_factory=PermissionsSpec)
    config_schema: str | None = Field(default=None, max_length=256)

    @field_validator("id")
    @classmethod
    def _validate_id(cls, v: str) -> str:
        if not PLUGIN_ID_RE.match(v):
            raise ValueError("plugin id must match ^[a-z][a-z0-9_]{1,63}$")
        return v

    @field_validator("version")
    @classmethod
    def _validate_semver(cls, v: str) -> str:
        if not SEMVER_RE.match(v):
            raise ValueError(f"version must be SemVer: {v!r}")
        return v

    @field_validator("manifest_version")
    @classmethod
    def _validate_manifest_version(cls, v: str) -> str:
        if not re.match(r"^1\.\d+$", v):
            raise ValueError(f"unsupported manifest_version (host supports 1.x): {v!r}")
        return v

    @field_validator("api_version", "engines_host")
    @classmethod
    def _validate_specifier(cls, v: str) -> str:
        try:
            SpecifierSet(v)
        except InvalidSpecifier as e:
            raise ValueError(f"invalid version specifier: {v!r} ({e})") from e
        return v

    @model_validator(mode="after")
    def _no_self_dependency(self) -> PluginManifest:
        if self.id in self.requires.hard:
            raise ValueError(f"plugin {self.id!r} cannot hard-depend on itself")
        return self


MANIFEST_MODELS: dict[str, type[BaseModel]] = {"1": PluginManifest}


def parse_manifest(toml_dict: dict[str, Any]) -> PluginManifest:
    mv = toml_dict.get("manifest_version", "1.0")
    if not isinstance(mv, str):
        raise UnsupportedManifestVersion(f"manifest_version must be a string: {mv!r}")
    major = mv.split(".")[0]
    model = MANIFEST_MODELS.get(major)
    if model is None:
        raise UnsupportedManifestVersion(
            f"unsupported manifest major version {major!r}"
        )
    try:
        return model.model_validate(toml_dict)  # type: ignore[return-value]
    except ValidationError as e:
        raise ManifestValidationError(str(e)) from e


def load_manifest(path: str | Path) -> PluginManifest:
    p = Path(path)
    with p.open("rb") as f:
        data = tomllib.load(f)
    return parse_manifest(data)
