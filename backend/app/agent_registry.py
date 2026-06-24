from .agents import Cara, Penny, Eva, Stan, Sonny

# Single shared instances — all state lives in OpenSearch + Postgres
registry = {
    "cara": Cara(),
    "penny": Penny(),
    "eva": Eva(),
    "stan": Stan(),
    "sonny": Sonny(),
}
