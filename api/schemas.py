from typing import Literal
from pydantic import BaseModel, ConfigDict, Field
ModelName=Literal['stub','baseline','crf','rubert','baseline_enhanced','crf_enhanced','rubert_enhanced']
class TextIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    text:str
    model:ModelName='crf'
class Entity(BaseModel):
    text:str
    type:Literal['INGREDIENT','QUANTITY','UNIT','ACTION','DURATION']
    start:int
    end:int
    score:float|None=Field(ge=0,le=1)
class DisplayEntity(Entity):
    source:Literal['model','postprocessing']
class NormalizedAmount(BaseModel):
    kind:Literal['exact','range','qualitative','unknown']
    value:float|None=None
    min:float|None=None
    max:float|None=None
    approximate:bool=False
class NormalizeIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    amounts:list[str]=Field(max_length=200)
class Ingredient(BaseModel):
    name:str
    amount:str|None
    unit:str|None
    normalized_amount:NormalizedAmount|None=None
class MeasureComponent(BaseModel):
    amount:str
    unit:str
class PackageSize(MeasureComponent):
    normalized_amount:NormalizedAmount
class RecipeChoice(Ingredient):
    display_name:str|None=None
    source:Literal['model','postprocessing','manual']
    evidence:str
    unit_category:str|None=None
    unit_source:Literal['explicit','inferred']|None=None
    quantity_source:Literal['explicit','inferred','derived']|None=None
    modifier:str|None=None
    components:list[MeasureComponent]=Field(default_factory=list)
    package_size:PackageSize|None=None
    package_total:PackageSize|None=None
class RecipeItem(RecipeChoice):
    alternatives:list[str]=Field(default_factory=list)
    alternative_items:list[RecipeChoice]=Field(default_factory=list)
class Step(BaseModel):
    action:str
    duration:str|None
class Metadata(BaseModel):
    model:ModelName
    processing_time_ms:float
    entity_count:int
    experiment:str|None=None
    label_version:str|None=None
class Result(BaseModel):
    entities:list[Entity]
    enhanced_entities:list[DisplayEntity]=Field(default_factory=list)
    ingredients:list[Ingredient]
    recipe_items:list[RecipeItem]=Field(default_factory=list)
    steps:list[Step]
    metadata:Metadata

RealModel=Literal['baseline','crf','rubert','baseline_enhanced','crf_enhanced','rubert_enhanced']
class CompareIn(BaseModel):
    model_config=ConfigDict(extra='forbid')
    text:str
    models:list[RealModel]=Field(default_factory=lambda:['baseline','crf','rubert'],min_length=2,max_length=6)
class Agreement(BaseModel):
    models:list[RealModel]
    intersection:int
    union:int
    jaccard:float|None
class SpanAgreement(BaseModel):
    text:str
    type:Literal['INGREDIENT','QUANTITY','UNIT','ACTION','DURATION']
    start:int
    end:int
    models:list[RealModel]
class CompareResult(BaseModel):
    results:dict[RealModel,Result]
    agreement:list[Agreement]
    spans:list[SpanAgreement]
