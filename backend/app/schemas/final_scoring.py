from pydantic import BaseModel, ConfigDict, Field, model_validator


class FinalScoringPolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=3, max_length=160)
    ats_weight: float = Field(ge=0, le=100)
    assessment_weight: float = Field(ge=0, le=100)
    interview_weight: float = Field(ge=0, le=100)
    reason: str = Field(min_length=5, max_length=2000)

    @model_validator(mode="after")
    def weights_total_one_hundred(self):
        total = self.ats_weight + self.assessment_weight + self.interview_weight
        if abs(total - 100.0) > 0.001:
            raise ValueError("ATS, assessment and interview weights must total exactly 100%.")
        if not any((self.ats_weight, self.assessment_weight, self.interview_weight)):
            raise ValueError("At least one final-score component must have a positive weight.")
        return self


class FinalScoringPolicyApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=5, max_length=2000)
