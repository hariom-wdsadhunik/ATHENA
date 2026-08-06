# Chapter 22: Extending ATHENA (Developer Recipes)

## 1. Purpose

This chapter provides step-by-step developer recipes for safely adding new feature transformers, trading strategies, statistical validators, REST API endpoints, and Workspace UI widgets without breaking existing framework contracts.

---

## 2. Recipe 1: Adding a New Feature Transformer

1. Create a new module or class in `src/athena/features/transformers.py`:
   ```python
   class MACDFeatureTransformer(FeatureTransformer):
       """Moving Average Convergence Divergence Transformer."""
       
       def __init__(self, fast: int = 12, slow: int = 26, signal: int = 9) -> None:
           super().__init__("macd")
           self.fast = fast
           self.slow = slow
           self.signal = signal

       def transform(self, table: pa.Table) -> pa.Table:
           close = table["close"].to_numpy()
           fast_ema = compute_ema(close, self.fast)
           slow_ema = compute_ema(close, self.slow)
           macd_line = fast_ema - slow_ema
           
           macd_arr = pa.array(macd_line, type=pa.float64())
           return table.append_column("macd", macd_arr)

       def get_feature_names(self) -> list[str]:
           return ["macd"]
   ```
2. Add unit test in `tests/unit/test_features.py`.
3. Add zero-leakage audit test in `tests/statistical/test_zero_leakage.py`.

---

## 3. Recipe 2: Adding a New Strategy

1. Create a new strategy class inheriting from `BaseStrategy` in `src/athena/strategy/sdk.py`:
   ```python
   class BreakoutStrategy(BaseStrategy):
       """Donchian Channel Breakout Strategy."""
       
       def generate_signals(self, table: pa.Table) -> SignalSeries:
           high = table["high"].to_numpy()
           low = table["low"].to_numpy()
           close = table["close"].to_numpy()
           
           # Compute N-bar upper/lower bands
           # Return SignalSeries(strategy_id=self.strategy_id, timestamps=..., weights=...)
   ```
2. Register strategy in `StrategySDK` factory.
3. Add unit test in `tests/unit/test_strategy.py`.

---

## 4. Recipe 3: Adding a New REST API Endpoint

1. Define request/response Pydantic models in target route module (e.g. `src/athena/workspace/server/routes/datasets.py`).
2. Add route decorator with OpenAPI metadata:
   ```python
   @router.get("/custom_endpoint", response_model=CustomResponse, summary="Custom Endpoint")
   def custom_endpoint() -> CustomResponse:
       ...
   ```
3. Add route unit test in `tests/unit/test_dataset_api.py`.

---

## 5. Recipe 4: Adding a New Workspace SPA View

1. Create component file in `src/athena/workspace/static/js/components/my_view.js`.
2. Add route in `src/athena/workspace/static/js/router.js` and `app.js`.
3. Add navigation link in `src/athena/workspace/static/index.html`.
4. Add component asset test in `tests/unit/test_workspace_ui.py`.

---

## 6. Knowledge Check (10 Questions)

1. What class must a custom feature transformer inherit from?
2. Which function must be implemented to declare feature column names?
3. How do you verify that a new transformer does not introduce lookahead bias?
4. What base class must custom trading strategies extend?
5. How are new strategy target weights validated?
6. What steps are required to add a new REST API endpoint to FastAPI?
7. Where are new SPA UI components added in the repository?
8. How is routing handled for new SPA views?
9. Which test file should be updated when adding a new strategy?
10. What quality gate commands must pass before merging new framework code?

---

## 7. Practical Exercises

### Exercise 22.1: Add a Dummy Transformer & Test It
Scaffold a custom `MovingAverageRatioTransformer` in `scratch/`, test its zero-leakage properties, and verify type checking using `mypy --strict`.
