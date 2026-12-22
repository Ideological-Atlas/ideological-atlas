from collections.abc import Iterator
from decimal import Decimal
from functools import lru_cache
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

from app.core.config import settings


def normalize_numbers(value: Any) -> Any:
    if isinstance(value, Decimal):
        number = float(value)
        return int(number) if number.is_integer() else number
    if isinstance(value, dict):
        return {key: normalize_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [normalize_numbers(item) for item in value]
    return value


@lru_cache
def get_dynamodb_resource() -> Any:
    kwargs: dict[str, Any] = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
        kwargs["aws_access_key_id"] = "local"
        kwargs["aws_secret_access_key"] = "local"
    return boto3.resource("dynamodb", **kwargs)


class DynamoTable:
    def __init__(self, name: str) -> None:
        self.name = name

    @property
    def table(self) -> Any:
        return get_dynamodb_resource().Table(self.name)

    def get(self, pk: str, sk: str) -> dict[str, Any] | None:
        response = self.table.get_item(Key={"pk": pk, "sk": sk})
        item = response.get("Item")
        if not item:
            return None
        normalized = normalize_numbers(item)
        return normalized if isinstance(normalized, dict) else None

    def put(self, item: dict[str, Any]) -> dict[str, Any]:
        self.table.put_item(Item=item)
        return item

    def transact(self, operations: list[dict[str, Any]]) -> bool:
        """Run several writes as one. False when any of their conditions is not met."""
        client = self.table.meta.client
        for operation in operations:
            for request in operation.values():
                request.setdefault("TableName", self.name)
        try:
            client.transact_write_items(TransactItems=operations)
        except client.exceptions.TransactionCanceledException as exc:
            codes = {reason.get("Code") for reason in exc.response.get("CancellationReasons", [])}
            if codes <= {None, "None", "ConditionalCheckFailed", "TransactionConflict"}:
                return False
            raise
        return True

    def delete_owned(self, key: dict[str, str], attribute: str, owner: str) -> None:
        """Delete an item only when it still points to its expected owner."""
        try:
            self.table.delete_item(
                Key=key,
                ConditionExpression="#owner = :owner",
                ExpressionAttributeNames={"#owner": attribute},
                ExpressionAttributeValues={":owner": owner},
            )
        except self.table.meta.client.exceptions.ConditionalCheckFailedException:
            return

    def increment(self, pk: str, sk: str, attribute: str) -> None:
        self.table.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression="ADD #counter :one",
            ExpressionAttributeNames={"#counter": attribute},
            ExpressionAttributeValues={":one": 1},
        )

    def delete(self, pk: str, sk: str) -> None:
        self.table.delete_item(Key={"pk": pk, "sk": sk})

    def update(self, pk: str, sk: str, values: dict[str, Any]) -> dict[str, Any]:
        if not values:
            item = self.get(pk, sk)
            return item or {}

        names = {f"#f{index}": key for index, key in enumerate(values)}
        placeholders = {f":v{index}": value for index, value in enumerate(values.values())}
        expression = "SET " + ", ".join(
            f"{name} = {placeholder}"
            for name, placeholder in zip(names, placeholders, strict=False)
        )

        response = self.table.update_item(
            Key={"pk": pk, "sk": sk},
            UpdateExpression=expression,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=placeholders,
            ReturnValues="ALL_NEW",
        )
        attributes = normalize_numbers(response.get("Attributes", {}))
        return attributes if isinstance(attributes, dict) else {}

    def query(
        self,
        pk: str,
        sk_prefix: str | None = None,
        index_name: str | None = None,
        scan_forward: bool = True,
        limit: int | None = None,
        exclusive_start_key: dict[str, Any] | None = None,
        sk_from: str | None = None,
    ) -> dict[str, Any]:
        pk_attribute = (
            "pk" if index_name is None else f"{index_name.replace('GSI', 'gsi').lower()}pk"
        )
        sk_attribute = (
            "sk" if index_name is None else f"{index_name.replace('GSI', 'gsi').lower()}sk"
        )

        condition: Any = Key(pk_attribute).eq(pk)
        if sk_prefix:
            condition = condition & Key(sk_attribute).begins_with(sk_prefix)
        elif sk_from:
            condition = condition & Key(sk_attribute).gte(sk_from)

        kwargs: dict[str, Any] = {
            "KeyConditionExpression": condition,
            "ScanIndexForward": scan_forward,
        }
        if index_name:
            kwargs["IndexName"] = index_name
        if limit:
            kwargs["Limit"] = limit
        if exclusive_start_key:
            kwargs["ExclusiveStartKey"] = exclusive_start_key

        response = self.table.query(**kwargs)
        response["Items"] = normalize_numbers(response.get("Items", []))
        return response if isinstance(response, dict) else {}

    def query_all(
        self,
        pk: str,
        sk_prefix: str | None = None,
        index_name: str | None = None,
        scan_forward: bool = True,
        limit: int | None = None,
        sk_from: str | None = None,
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        start_key: dict[str, Any] | None = None

        while True:
            response = self.query(
                pk=pk,
                sk_prefix=sk_prefix,
                index_name=index_name,
                scan_forward=scan_forward,
                limit=limit,
                exclusive_start_key=start_key,
                sk_from=sk_from,
            )
            items.extend(response.get("Items", []))
            start_key = response.get("LastEvaluatedKey")
            if not start_key:
                break
            if limit and len(items) >= limit:
                break

        return items

    def iterate(self, pk: str, index_name: str | None = None) -> Iterator[dict[str, Any]]:
        """Walk a partition page by page, without holding all of it in memory."""
        start_key: dict[str, Any] | None = None
        while True:
            response = self.query(pk=pk, index_name=index_name, exclusive_start_key=start_key)
            yield from response.get("Items", [])
            start_key = response.get("LastEvaluatedKey")
            if not start_key:
                return

    def batch_put(self, items: list[dict[str, Any]]) -> None:
        with self.table.batch_writer() as batch:
            for item in items:
                batch.put_item(Item=item)

    def batch_delete(self, keys: list[dict[str, str]]) -> None:
        with self.table.batch_writer() as batch:
            for key in keys:
                batch.delete_item(Key=key)


def table() -> DynamoTable:
    return DynamoTable(settings.table_name)
