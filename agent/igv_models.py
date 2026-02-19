from typing import Optional, Dict, Union, Callable, List
from typing_extensions import Annotated
from pydantic import BaseModel, Field, HttpUrl


class TrackModel(BaseModel):
    type: Optional[str] = None
    sourceType: str = "file"
    format: Optional[str] = None
    name: str
    url: Optional[Union[HttpUrl, Callable[[], str]]] = None
    indexURL: Optional[Union[HttpUrl, Callable[[], str]]] = None
    indexed: Optional[bool] = None
    order: Optional[Annotated[int, Field(ge=0)]] = None
    color: Optional[Annotated[str, Field(
        pattern=r'^#(?:[0-9a-fA-F]{3}){1,2}$|^rgb\((\d{1,3}),(\d{1,3}),(\d{1,3})\)$')]] = None
    height: Annotated[int, Field(ge=0)] = 50
    autoHeight: bool = False
    minHeight: Annotated[int, Field(ge=0)] = 50
    maxHeight: Annotated[int, Field(ge=0)] = 500
    visibilityWindow: Optional[Annotated[int, Field(ge=0)]] = None
    removable: bool = True
    headers: Optional[Dict[str, str]] = None
    oauthToken: Optional[Union[str, Callable[[], str]]] = None


class GuideLineModel(BaseModel):
    """
    Model for a guide line configuration.
    """
    color: str
    y: float
    dotted: Optional[bool] = False


class WigTrackModel(TrackModel):
    """
    Model for a wig track configuration.

    Associated File Formats: wig, bigWig, bedGraph
    """
    type: str = "wig"
    autoscale: Optional[bool] = None
    autoscaleGroup: Optional[str] = None
    min: float = Field(default=0, ge=0)
    max: Optional[Annotated[float, Field(ge=0)]] = None
    color: Union[str, Callable[[float], str]] = "rgb(150,150,150)"
    altColor: Optional[Union[str, Callable[[float], str]]] = None
    guideLines: Optional[List[GuideLineModel]] = None
    graphType: str = Field(
        default="bar", pattern=r"^(bar|points)$")
    flipAxis: bool = False
    windowFunction: str = Field(
        default="mean", pattern=r"^(min|max|mean)$")


class IGVModel(BaseModel):
    genome: Annotated[str, Field(pattern=r'^(hg38|hg19)$')]
    locus: Annotated[str, Field(pattern=r'^chr[0-9XYM]+:[0-9,]+-[0-9,]+$')]
    tracks: List[TrackModel]