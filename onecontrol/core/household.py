"""Validate local observations. No device clients or command handlers."""
from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    source: Literal["app", "discovery"]
    at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}([:]\d{2})?[+-]\d{2}:\d{2}$")

    @model_validator(mode="after")
    def timestamp(self):
        if datetime.fromisoformat(self.at).tzinfo is None:
            raise ValueError("Include timezone")
        return self


class Meal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}([:]\d{2})?[+-]\d{2}:\d{2}$")
    portions: int = Field(gt=0, le=999)


class Feeder(Observation):
    source: Literal["app"]
    label: str = Field(max_length=40)
    low_icon: bool | None = None
    planned: Meal | None = None
    records: list[Meal] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def chronology(self):
        at = datetime.fromisoformat(self.at)
        if len({(m.at,m.portions) for m in self.records}) != len(self.records):
            raise ValueError("Duplicate record")
        for meal in self.records:
            if datetime.fromisoformat(meal.at) > at:
                raise ValueError("Future record")
        if self.planned and datetime.fromisoformat(self.planned.at) <= at:
            raise ValueError("Expected next planned meal at snapshot time")
        return self


class Climate(Observation):
    source: Literal["app"]
    model: str = Field(max_length=32)
    firmware: str = Field(max_length=32)
    degrees: float | None = None
    humidity: float | None = Field(default=None, ge=0, le=100)
    heat: Literal["On", "Off"] | None = None
    humidifier: Literal["Manual / Off", "Manual / On", "Auto / Off", "Auto / On"] | None = None
    vent: Literal["Manual / Off", "Manual / On", "Auto / Off", "Auto / On"] | None = None


class Asset(Observation):
    kind: Literal["KP125M A","KP125M B","C200","C210","myQ"]
    online: bool | None = None
    power: bool | None = None
    watts: float | None = Field(default=None,ge=0)
    total: float | None = Field(default=None,ge=0)
    door: Literal["open","closed","unknown"] | None = None

    @model_validator(mode="after")
    def scope(self):
        if self.door is not None and (self.kind!="myQ" or self.source!="app"):
            raise ValueError("Invalid door observation")
        if any(v is not None for v in (self.power,self.watts,self.total)) and (
            not self.kind.startswith("KP125M") or self.source!="app"
        ):
            raise ValueError("Not an outlet reading")
        return self


class Household(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    climate: Climate
    feeder: Feeder
    assets: list[Asset] = Field(default_factory=list,max_length=5)

    def report(self):
        if len({a.kind for a in self.assets})!=len(self.assets):
            raise ValueError("Duplicate asset")
        data=self.model_dump()
        meals=sorted(self.feeder.records,key=lambda m:datetime.fromisoformat(m.at),reverse=True)
        tz=datetime.fromisoformat(self.feeder.at).tzinfo
        days={}
        for meal in meals:
            day=datetime.fromisoformat(meal.at).astimezone(tz).date().isoformat()
            days.setdefault(day,[]).append(meal.model_dump())
        data["days"]=[dict(day=k,entries=v,total=sum(m["portions"] for m in v)) for k,v in days.items()]
        return data
