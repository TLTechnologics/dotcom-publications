def missing_author(author) -> list[str]:
    return [label for label, value in (
        ("name", author.name), ("biography", author.bio),
        ("profile image", author.profile_picture), ("email", author.email),
    ) if not value or not str(value).strip()]


def missing_publisher(publisher) -> list[str]:
    return [label for label, value in (
        ("name", publisher.name), ("description", publisher.description),
        ("logo", publisher.logo_url), ("email", publisher.email),
    ) if not value or not str(value).strip()]


def missing_category(category) -> list[str]:
    return [label for label, value in (
        ("name", category.name), ("slug", category.slug),
        ("description", category.description), ("image", category.image_url),
    ) if not value or not str(value).strip()]
