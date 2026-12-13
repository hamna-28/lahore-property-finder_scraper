from typing import Optional
from pydantic import BaseModel, Field, model_validator


class PropertySearchRequest(BaseModel):
    # The search remains fixed to active properties for sale in Lahore.
    category: Optional[str] = Field(default=None)
    place: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="Optional Lahore locality, e.g. Lake City, DHA Defence, Bahria Town.",
    )
    min_price: Optional[int] = Field(default=None, ge=0)
    max_price: Optional[int] = Field(default=None, ge=0)
    # 6 means 6 or more bedrooms in the website's selector.
    bedrooms: Optional[int] = Field(default=None, ge=0, le=20)
    max_pages: int = Field(default=25, ge=1, le=25)

    @model_validator(mode="after")
    def validate_price_range(self):
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price cannot be greater than max_price")
        return self
