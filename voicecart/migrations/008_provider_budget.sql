-- Reserve capacity before a paid/credit-backed call. A restart cannot reset it.
CREATE TABLE provider_budget (
    scope text NOT NULL,
    day date NOT NULL DEFAULT CURRENT_DATE,
    requests integer NOT NULL CHECK (requests >= 0),
    units bigint NOT NULL CHECK (units >= 0),
    PRIMARY KEY(scope,day)
);
