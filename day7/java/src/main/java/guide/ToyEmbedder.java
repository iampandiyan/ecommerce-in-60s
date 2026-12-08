package guide;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * A TOY "embedding model" so lesson 12 needs no API key and no download.
 * Bag of words + character trigrams hashed into 64 slots, plus a few hand-made synonym groups.
 * It is deterministic and free. Its quality says NOTHING about a real model (bge-m3, OpenAI ...): it only teaches the plumbing.
 * (Same idea as toy_embedder.py in the Python lessons.)
 */
public final class ToyEmbedder {
    public static final int DIMS = 64;
    public static final String MODEL_KEY = "toyhash";

    private static final List<List<String>> CONCEPTS = List.of(
            List.of("rain", "raincoat", "monsoon", "wet", "drizzle", "waterproof", "dry", "poncho", "umbrella", "gumboot"),
            List.of("headphone", "headset", "earphone", "earbud", "neckband", "audio"),
            List.of("charger", "charge", "charging", "wireless", "power"),
            List.of("boot", "shoe", "sneaker", "sandal", "trail", "hiking", "muddy"),
            List.of("bottle", "flask", "cold", "insulated", "thermos"),
            List.of("lamp", "light", "led", "study", "desk"),
            List.of("fry", "fryer", "crispy", "oil", "cooking", "appliance"),
            List.of("bag", "backpack", "duffel", "pouch"));
    private static final Map<String, Integer> CONCEPT_OF = new java.util.HashMap<>();

    static {
        for (int i = 0; i < CONCEPTS.size(); i++) {
            for (String w : CONCEPTS.get(i)) {
                CONCEPT_OF.put(w, i);
            }
        }
    }

    private static final Pattern WORD = Pattern.compile("[a-z0-9]+");

    private ToyEmbedder() {}

    /** The field name carries the model and the size, so two models can live side by side in one index. */
    public static String fieldName() {
        return "vec_" + MODEL_KEY + "_" + DIMS;
    }

    private static String stem(String w) {
        return w.length() > 3 && w.endsWith("s") ? w.substring(0, w.length() - 1) : w;
    }

    private static int[] slot(String token) {
        try {
            byte[] d = MessageDigest.getInstance("MD5").digest(token.getBytes(StandardCharsets.UTF_8));
            int n = ((d[0] & 0xff) << 24) | ((d[1] & 0xff) << 16) | ((d[2] & 0xff) << 8) | (d[3] & 0xff);
            return new int[] {(int) ((n & 0xffffffffL) % DIMS), (d[4] & 0xff) % 2 == 0 ? 1 : -1};
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    public static List<Float> embed(String text) {
        double[] vec = new double[DIMS];
        Matcher m = WORD.matcher(text.toLowerCase(Locale.ROOT));
        while (m.find()) {
            String word = stem(m.group());
            Integer concept = CONCEPT_OF.get(word);
            if (concept != null) {
                int[] s = slot("concept" + concept);
                vec[s[0]] += 2.0 * s[1];
            }
            int[] s = slot(word);
            vec[s[0]] += s[1];
            String padded = "^" + word + "$";
            for (int i = 0; i < padded.length() - 2; i++) {
                int[] t = slot(padded.substring(i, i + 3));
                vec[t[0]] += 0.3 * t[1];
            }
        }
        double norm = 0;
        for (double x : vec) {
            norm += x * x;
        }
        norm = Math.sqrt(norm);
        if (norm == 0) {
            norm = 1;
        }
        List<Float> out = new ArrayList<>(DIMS);
        for (double x : vec) {
            out.add((float) (x / norm));
        }
        return out;
    }
}
