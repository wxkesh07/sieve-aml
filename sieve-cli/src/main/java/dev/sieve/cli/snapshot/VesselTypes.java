package dev.sieve.cli.snapshot;

import dev.sieve.core.model.EntityType;
import dev.sieve.core.model.Identifier;
import dev.sieve.core.model.IdentifierType;
import dev.sieve.core.model.NameInfo;
import dev.sieve.core.model.SanctionedEntity;
import dev.sieve.match.NameNormalizer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * Gives every listing of a ship the vessel type and its IMO number, so that the lists of one ship
 * fold into one party.
 *
 * <p>Many lists only say whether a record is a person or not, so they list a ship as a generic
 * entity (the UN list, the South African and Argentine copies of it, the EU list) and some write
 * its IMO number only in the remarks ({@code IMO: 9058713.}). The cross-list matching never joins
 * records of different types, so a ship listed by five authorities showed as several profiles.
 *
 * <p>A record that is not a person becomes a vessel when an IMO number it states belongs to a ship
 * that a list types as a vessel, and one of its names is one of that ship's names. The name check
 * keeps a shipping company apart from a ship it owns when a remark mentions the ship's number.
 * Vessel records also gain an IMO identifier when they state the number only in their names or
 * remarks, so ships renamed since their listing still meet on the number.
 */
public final class VesselTypes {

    private static final Logger log = LoggerFactory.getLogger(VesselTypes.class);

    /**
     * An IMO number written out: {@code IMO 9058713}, {@code IMO: 9058713}, {@code IMO no.
     * 9058713}.
     */
    private static final Pattern IMO_TEXT =
            Pattern.compile(
                    "\\bIMO\\b[^0-9A-Za-z]{0,3}(?:n(?:o|umber)\\.?\\s*:?\\s*)?(\\d{7})\\b",
                    Pattern.CASE_INSENSITIVE);

    private static final Pattern SEVEN_DIGITS =
            Pattern.compile("(?:IMO)?\\s*(\\d{7})", Pattern.CASE_INSENSITIVE);

    private VesselTypes() {}

    /**
     * Retypes the ship records of every list.
     *
     * @param fetched every list of tonight's snapshot
     * @return the lists, with ship records typed as vessels and carrying their IMO numbers
     */
    public static List<FetchedSource> apply(List<FetchedSource> fetched) {
        Map<String, Set<String>> shipNames = new HashMap<>();
        for (FetchedSource source : fetched) {
            for (SanctionedEntity entity : source.entities()) {
                if (entity.entityType() == EntityType.VESSEL) {
                    for (String imo : imoNumbers(entity)) {
                        shipNames
                                .computeIfAbsent(imo, k -> new LinkedHashSet<>())
                                .addAll(names(entity));
                    }
                }
            }
        }

        int retyped = 0;
        int numbered = 0;
        List<FetchedSource> out = new ArrayList<>(fetched.size());
        for (FetchedSource source : fetched) {
            List<SanctionedEntity> entities = new ArrayList<>(source.entities().size());
            boolean changed = false;
            for (SanctionedEntity entity : source.entities()) {
                SanctionedEntity result = retype(entity, shipNames);
                if (result != entity) {
                    changed = true;
                    if (entity.entityType() == EntityType.VESSEL) {
                        numbered++;
                    } else {
                        retyped++;
                    }
                }
                entities.add(result);
            }
            out.add(
                    changed
                            ? new FetchedSource(
                                    source.source(),
                                    source.status(),
                                    entities,
                                    source.metadata(),
                                    source.duration(),
                                    source.error(),
                                    source.staleSince())
                            : source);
        }
        log.info(
                "Vessel records typed [retyped={}, imoAdded={}, ships={}]",
                retyped,
                numbered,
                shipNames.size());
        return out;
    }

    /** The record as a vessel with its IMO numbers as identifiers, or the record itself. */
    static SanctionedEntity retype(SanctionedEntity entity, Map<String, Set<String>> shipNames) {
        EntityType type = entity.entityType();
        if (type != EntityType.VESSEL && !type.isLegalEntity()) {
            return entity;
        }
        Set<String> imos = imoNumbers(entity);
        if (imos.isEmpty()) {
            return entity;
        }
        if (type != EntityType.VESSEL) {
            Set<String> own = names(entity);
            boolean sameShip = false;
            for (String imo : imos) {
                Set<String> known = shipNames.get(imo);
                if (known != null && own.stream().anyMatch(known::contains)) {
                    sameShip = true;
                    break;
                }
            }
            if (!sameShip) {
                return entity;
            }
        }
        List<Identifier> identifiers = new ArrayList<>(entity.identifiers());
        Set<String> stated = new LinkedHashSet<>();
        for (Identifier identifier : entity.identifiers()) {
            if (identifier.type() == IdentifierType.IMO_NUMBER) {
                Matcher m = SEVEN_DIGITS.matcher(identifier.value().strip());
                if (m.matches()) {
                    stated.add(m.group(1));
                }
            }
        }
        for (String imo : imos) {
            if (!stated.contains(imo)) {
                identifiers.add(new Identifier(IdentifierType.IMO_NUMBER, imo, null, null));
            }
        }
        if (type == EntityType.VESSEL && identifiers.size() == entity.identifiers().size()) {
            return entity;
        }
        return entity.retyped(EntityType.VESSEL, identifiers);
    }

    /**
     * Every IMO number the record states in its identifiers or names, or else the one number its
     * remarks state.
     */
    static Set<String> imoNumbers(SanctionedEntity entity) {
        Set<String> imos = new LinkedHashSet<>();
        for (Identifier identifier : entity.identifiers()) {
            String value = identifier.value().strip();
            if (identifier.type() == IdentifierType.IMO_NUMBER) {
                Matcher m = SEVEN_DIGITS.matcher(value);
                if (m.matches()) {
                    imos.add(m.group(1));
                }
            } else {
                find(value, imos);
            }
        }
        find(entity.primaryName().fullName(), imos);
        for (NameInfo alias : entity.aliases()) {
            find(alias.fullName(), imos);
        }
        if (imos.isEmpty()) {
            // A remark may name other ships too, so it counts only when it names one
            Set<String> inRemarks = new LinkedHashSet<>();
            find(entity.remarks(), inRemarks);
            if (inRemarks.size() == 1) {
                imos.addAll(inRemarks);
            }
        }
        return imos;
    }

    private static void find(String text, Set<String> imos) {
        if (text == null || text.isEmpty()) {
            return;
        }
        Matcher m = IMO_TEXT.matcher(text);
        while (m.find()) {
            imos.add(m.group(1));
        }
    }

    private static Set<String> names(SanctionedEntity entity) {
        Set<String> names = new LinkedHashSet<>();
        add(names, entity.primaryName().fullName());
        for (NameInfo alias : entity.aliases()) {
            add(names, alias.fullName());
        }
        return names;
    }

    private static void add(Set<String> names, String name) {
        if (name == null) {
            return;
        }
        String normalized = NameNormalizer.normalize(name, EntityType.VESSEL);
        if (!normalized.isBlank()) {
            names.add(normalized);
        }
    }
}
